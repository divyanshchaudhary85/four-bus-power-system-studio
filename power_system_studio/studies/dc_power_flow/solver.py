"""Lossless linear DC power flow for educational AC/DC comparison."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from power_system_studio.domain.enums import BusType, StudyStatus
from power_system_studio.domain.equipment import Line, Transformer
from power_system_studio.domain.results import (
    BranchResult,
    BusResult,
    IterationRecord,
    LoadFlowResult,
)
from power_system_studio.studies.common.network_model import (
    NetworkCase,
    line_impedance_and_charging_pu,
    transformer_impedance_pu,
)


class DCPowerFlowSolver:
    """Solve Bθ=P while assuming |V|=1 pu, small angles, and no losses."""

    def __init__(self, tolerance: float = 1e-8):
        self.tolerance = tolerance

    def solve(
        self,
        case: NetworkCase,
        progress: Callable[[int, float], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> LoadFlowResult:
        messages = [
            "Starting linear DC power flow.",
            "Assumptions: all voltage magnitudes are 1.0 pu, resistance/losses and reactive power are ignored, and angle differences are small.",
            "Use AC Newton-Raphson when voltage magnitude, MVAr, charging, taps, or losses matter.",
        ]
        if cancelled and cancelled():
            return LoadFlowResult(
                StudyStatus.CANCELLED,
                False,
                0,
                self.tolerance,
                messages=messages,
                method="DC Power Flow",
            )

        size = len(case.bus_ids)
        b_matrix = np.zeros((size, size), dtype=float)
        phase_injection = np.zeros(size, dtype=float)
        branch_data: list[tuple[Line | Transformer, int, int, float, float]] = []
        for branch in case.project.active_branches():
            i = case.index_by_bus[branch.from_bus]
            j = case.index_by_bus[branch.to_bus]
            if isinstance(branch, Line):
                impedance, _ = line_impedance_and_charging_pu(branch, case.project)
                reactance = impedance.imag
                tap = 1.0
                phase_shift = 0.0
            else:
                reactance = transformer_impedance_pu(branch, case.project).imag
                tap = branch.tap_ratio
                phase_shift = np.radians(branch.phase_shift_deg)
            if abs(reactance) <= 1e-12 or tap <= 0:
                messages.append(
                    f"{branch.name} has zero reactance or an invalid tap, so the DC susceptance matrix cannot be formed."
                )
                return LoadFlowResult(
                    StudyStatus.INVALID,
                    False,
                    0,
                    self.tolerance,
                    messages=messages,
                    ybus=case.ybus.tolist(),
                    method="DC Power Flow",
                )
            coupling = 1.0 / (reactance * tap)
            b_matrix[i, i] += coupling
            b_matrix[i, j] -= coupling
            b_matrix[j, i] -= coupling
            b_matrix[j, j] += coupling
            phase_injection[i] -= coupling * phase_shift
            phase_injection[j] += coupling * phase_shift
            branch_data.append((branch, i, j, coupling, phase_shift))

        slack = next(
            i for i, kind in enumerate(case.bus_types) if kind is BusType.SLACK
        )
        non_slack = [i for i in range(size) if i != slack]
        angles = np.zeros(size, dtype=float)
        angles[slack] = case.angle_initial_rad[slack]
        reduced = b_matrix[np.ix_(non_slack, non_slack)]
        right_hand = (
            case.specified_p_pu[non_slack]
            - phase_injection[non_slack]
            - b_matrix[np.ix_(non_slack, [slack])].ravel() * angles[slack]
        )
        try:
            angles[non_slack] = np.linalg.solve(reduced, right_hand)
        except np.linalg.LinAlgError:
            messages.append(
                "The reduced DC susceptance matrix is singular. Check for an island or a zero-reactance connection."
            )
            return LoadFlowResult(
                StudyStatus.NOT_CONVERGED,
                False,
                0,
                self.tolerance,
                messages=messages,
                ybus=case.ybus.tolist(),
                method="DC Power Flow",
            )

        p_injection = b_matrix @ angles + phase_injection
        mismatch = case.specified_p_pu[non_slack] - p_injection[non_slack]
        maximum_mismatch = float(np.max(np.abs(mismatch))) if mismatch.size else 0.0
        if progress:
            progress(1, maximum_mismatch)
        history = [
            IterationRecord(
                1,
                maximum_mismatch,
                (),
                tuple(case.bus_names[i] for i in non_slack),
                "One linear solve; voltage magnitudes and reactive power are not calculated.",
            )
        ]
        base = case.project.system_base_mva
        bus_results: list[BusResult] = []
        for index, bus_id in enumerate(case.bus_ids):
            bus_results.append(
                BusResult(
                    bus_id,
                    case.bus_names[index],
                    1.0,
                    float(np.degrees(angles[index])),
                    float(p_injection[index] * base),
                    0.0,
                    False,
                )
            )

        branch_results: list[BranchResult] = []
        for branch, i, j, coupling, phase_shift in branch_data:
            from_p = coupling * (angles[i] - angles[j] - phase_shift) * base
            loading = abs(from_p) / branch.mva_rating * 100.0
            branch_results.append(
                BranchResult(
                    branch.id,
                    branch.name,
                    case.bus_names[i],
                    case.bus_names[j],
                    float(from_p),
                    0.0,
                    float(-from_p),
                    0.0,
                    0.0,
                    0.0,
                    float(loading),
                    loading > 100.0,
                )
            )
        messages.append(
            f"DC power flow completed in one linear solve; maximum P mismatch={maximum_mismatch:.3e} pu."
        )
        return LoadFlowResult(
            StudyStatus.CONVERGED,
            True,
            1,
            self.tolerance,
            bus_results,
            branch_results,
            history,
            0.0,
            0.0,
            messages,
            case.ybus.tolist(),
            "DC Power Flow",
        )

