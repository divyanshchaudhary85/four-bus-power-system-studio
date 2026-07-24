"""Calculation-ready arrays and admittance stamps derived from the domain model."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from power_system_studio.domain.enums import BusType, ImpedanceUnit
from power_system_studio.domain.equipment import Line, Transformer
from power_system_studio.domain.project import NetworkProject
from power_system_studio.studies.common.per_unit import (
    impedance_base_ohm,
    ohm_to_per_unit,
    split_impedance_magnitude,
)


@dataclass(frozen=True, slots=True)
class BranchStamp:
    """Four terminal-admittance terms for one pi-model branch."""

    branch: Line | Transformer
    from_index: int
    to_index: int
    yff: complex
    yft: complex
    ytf: complex
    ytt: complex


@dataclass(slots=True)
class NetworkCase:
    """Dense arrays for a maximum-four-bus numerical study."""

    project: NetworkProject
    bus_ids: list[str]
    bus_names: list[str]
    index_by_bus: dict[str, int]
    bus_types: list[BusType]
    voltage_initial: NDArray[np.float64]
    angle_initial_rad: NDArray[np.float64]
    specified_p_pu: NDArray[np.float64]
    specified_q_pu: NDArray[np.float64]
    load_q_mvar: NDArray[np.float64]
    shunt_q_mvar: NDArray[np.float64]
    generator_q_min_mvar: NDArray[np.float64]
    generator_q_max_mvar: NDArray[np.float64]
    has_generator: NDArray[np.bool_]
    ybus: NDArray[np.complex128]
    branch_stamps: list[BranchStamp]


def build_network_case(project: NetworkProject) -> NetworkCase:
    """Snapshot domain data into a per-unit calculation representation."""

    buses = [bus for bus in project.buses if bus.in_service]
    bus_ids = [bus.id for bus in buses]
    index_by_bus = {bus_id: index for index, bus_id in enumerate(bus_ids)}
    size = len(buses)
    voltage = np.array([bus.initial_voltage_pu for bus in buses], dtype=float)
    angles = np.radians([bus.initial_angle_deg for bus in buses]).astype(float)
    bus_types = [bus.bus_type for bus in buses]

    for grid in project.external_grids:
        if grid.in_service and grid.connected_bus in index_by_bus:
            index = index_by_bus[grid.connected_bus]
            voltage[index] = grid.voltage_pu
            angles[index] = np.radians(grid.angle_deg)
    for generator in project.generators:
        if generator.in_service and generator.connected_bus in index_by_bus:
            index = index_by_bus[generator.connected_bus]
            if bus_types[index] is BusType.PV:
                voltage[index] = generator.voltage_setpoint_pu

    p_mw = np.zeros(size)
    q_mvar = np.zeros(size)
    load_q = np.zeros(size)
    shunt_q = np.zeros(size)
    q_min = np.zeros(size)
    q_max = np.zeros(size)
    has_generator = np.zeros(size, dtype=bool)

    for generator in project.generators:
        if generator.in_service and generator.connected_bus in index_by_bus:
            index = index_by_bus[generator.connected_bus]
            p_mw[index] += generator.active_power_mw
            q_min[index] += generator.minimum_q_mvar
            q_max[index] += generator.maximum_q_mvar
            has_generator[index] = True
    for load in project.loads:
        if load.in_service and load.connected_bus in index_by_bus:
            index = index_by_bus[load.connected_bus]
            p_mw[index] -= load.active_power_mw
            q_mvar[index] -= load.reactive_power_mvar
            load_q[index] += load.reactive_power_mvar
    for shunt in project.shunts:
        if shunt.connected_bus in index_by_bus:
            index = index_by_bus[shunt.connected_bus]
            q_mvar[index] += shunt.injection_mvar
            shunt_q[index] += shunt.injection_mvar

    ybus = np.zeros((size, size), dtype=complex)
    stamps: list[BranchStamp] = []
    for branch in project.active_branches():
        if branch.from_bus not in index_by_bus or branch.to_bus not in index_by_bus:
            continue
        if isinstance(branch, Line):
            stamp = _line_stamp(branch, project, index_by_bus)
        else:
            stamp = _transformer_stamp(branch, project, index_by_bus)
        stamps.append(stamp)
        i, j = stamp.from_index, stamp.to_index
        ybus[i, i] += stamp.yff
        ybus[i, j] += stamp.yft
        ybus[j, i] += stamp.ytf
        ybus[j, j] += stamp.ytt

    return NetworkCase(
        project=project,
        bus_ids=bus_ids,
        bus_names=[bus.name for bus in buses],
        index_by_bus=index_by_bus,
        bus_types=bus_types,
        voltage_initial=voltage,
        angle_initial_rad=angles,
        specified_p_pu=p_mw / project.system_base_mva,
        specified_q_pu=q_mvar / project.system_base_mva,
        load_q_mvar=load_q,
        shunt_q_mvar=shunt_q,
        generator_q_min_mvar=q_min,
        generator_q_max_mvar=q_max,
        has_generator=has_generator,
        ybus=ybus,
        branch_stamps=stamps,
    )


def _line_stamp(
    line: Line,
    project: NetworkProject,
    index_by_bus: dict[str, int],
) -> BranchStamp:
    impedance, charging = line_impedance_and_charging_pu(line, project)
    resistance = impedance.real
    reactance = impedance.imag
    series = 1.0 / complex(resistance, reactance)
    half_shunt = 0.5j * charging
    return BranchStamp(
        line,
        index_by_bus[line.from_bus],
        index_by_bus[line.to_bus],
        series + half_shunt,
        -series,
        -series,
        series + half_shunt,
    )


def _transformer_stamp(
    transformer: Transformer,
    project: NetworkProject,
    index_by_bus: dict[str, int],
) -> BranchStamp:
    impedance = transformer_impedance_pu(transformer, project)
    series = 1.0 / impedance
    tap = transformer.tap_ratio * np.exp(1j * np.radians(transformer.phase_shift_deg))
    # Complex off-nominal tap is located at the from-bus terminal.
    yff = series / (abs(tap) ** 2)
    yft = -series / np.conj(tap)
    ytf = -series / tap
    return BranchStamp(
        transformer,
        index_by_bus[transformer.from_bus],
        index_by_bus[transformer.to_bus],
        yff,
        yft,
        ytf,
        series,
    )


def line_impedance_and_charging_pu(
    line: Line,
    project: NetworkProject,
) -> tuple[complex, float]:
    """Return a line's series impedance and total charging on system base."""

    from_bus = project.bus_by_id(line.from_bus)
    if from_bus is None:
        raise ValueError(f"Line {line.name} has no valid from bus.")
    if line.impedance_unit is ImpedanceUnit.OHM:
        resistance = ohm_to_per_unit(
            line.resistance, from_bus.nominal_kv, project.system_base_mva
        )
        reactance = ohm_to_per_unit(
            line.reactance, from_bus.nominal_kv, project.system_base_mva
        )
        # A physical charging entry is Siemens. Ypu = Ysiemens * Zbase.
        charging = line.charging_susceptance * impedance_base_ohm(
            from_bus.nominal_kv, project.system_base_mva
        )
    else:
        resistance = line.resistance
        reactance = line.reactance
        charging = line.charging_susceptance
    return complex(resistance, reactance), charging


def transformer_impedance_pu(
    transformer: Transformer,
    project: NetworkProject,
) -> complex:
    """Convert nameplate transformer impedance to the project system base."""

    magnitude = transformer.impedance_percent / 100.0
    magnitude *= project.system_base_mva / transformer.mva_rating
    return split_impedance_magnitude(magnitude, transformer.x_over_r)
