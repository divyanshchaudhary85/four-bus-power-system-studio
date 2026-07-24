"""Dataclass models for equipment supported by the four-bus network.

Power follows the injection convention: generation and capacitive MVAr are
positive injections; loads and reactor MVAr are withdrawals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4

from power_system_studio.domain.enums import (
    BusType,
    ImpedanceUnit,
    MeasurementType,
    ShuntKind,
    SwitchKind,
)


def new_identifier(prefix: str) -> str:
    """Create a short, human-readable, globally unlikely identifier."""

    return f"{prefix}_{uuid4().hex[:10]}"


@dataclass(slots=True)
class Equipment:
    """Common identity and service status for every modeled component."""

    id: str = field(default_factory=lambda: new_identifier("eq"))
    name: str = "Equipment"
    in_service: bool = True


@dataclass(slots=True)
class Bus(Equipment):
    """Electrical node at a single nominal voltage level."""

    id: str = field(default_factory=lambda: new_identifier("bus"))
    name: str = "Bus"
    nominal_kv: float = 230.0
    bus_type: BusType = BusType.PQ
    initial_voltage_pu: float = 1.0
    initial_angle_deg: float = 0.0
    minimum_voltage_pu: float = 0.95
    maximum_voltage_pu: float = 1.05
    base_mva: float = 100.0


@dataclass(slots=True)
class ExternalGrid(Equipment):
    """Stiff external network that establishes the slack-bus voltage."""

    id: str = field(default_factory=lambda: new_identifier("grid"))
    name: str = "External Grid"
    connected_bus: str = ""
    voltage_pu: float = 1.0
    angle_deg: float = 0.0
    short_circuit_mva: float = 5000.0
    x_over_r: float = 10.0
    minimum_p_mw: float = -9999.0
    maximum_p_mw: float = 9999.0
    minimum_q_mvar: float = -9999.0
    maximum_q_mvar: float = 9999.0


@dataclass(slots=True)
class Generator(Equipment):
    """Synchronous generator represented by a P/|V| setpoint in load flow."""

    id: str = field(default_factory=lambda: new_identifier("gen"))
    name: str = "Generator"
    connected_bus: str = ""
    active_power_mw: float = 0.0
    voltage_setpoint_pu: float = 1.0
    minimum_p_mw: float = 0.0
    maximum_p_mw: float = 9999.0
    minimum_q_mvar: float = -9999.0
    maximum_q_mvar: float = 9999.0
    positive_sequence_r_pu: float = 0.0
    positive_sequence_x_pu: float = 0.2


@dataclass(slots=True)
class Line(Equipment):
    """Positive-sequence pi-model transmission line."""

    id: str = field(default_factory=lambda: new_identifier("line"))
    name: str = "Transmission Line"
    from_bus: str = ""
    to_bus: str = ""
    resistance: float = 0.01
    reactance: float = 0.1
    charging_susceptance: float = 0.0
    impedance_unit: ImpedanceUnit = ImpedanceUnit.PER_UNIT
    mva_rating: float = 100.0
    length_km: float = 1.0


@dataclass(slots=True)
class Transformer(Equipment):
    """Two-winding transformer with an off-nominal complex tap on the from side."""

    id: str = field(default_factory=lambda: new_identifier("xfmr"))
    name: str = "Transformer"
    from_bus: str = ""
    to_bus: str = ""
    primary_kv: float = 230.0
    secondary_kv: float = 115.0
    mva_rating: float = 100.0
    impedance_percent: float = 10.0
    x_over_r: float = 10.0
    tap_ratio: float = 1.0
    phase_shift_deg: float = 0.0
    minimum_tap: float = 0.9
    maximum_tap: float = 1.1
    tap_step: float = 0.00625


@dataclass(slots=True)
class Load(Equipment):
    """Load connected to one bus; Phase 1 solves it as constant power."""

    id: str = field(default_factory=lambda: new_identifier("load"))
    name: str = "Load"
    connected_bus: str = ""
    active_power_mw: float = 0.0
    reactive_power_mvar: float = 0.0
    load_model: str = "Constant Power"
    constant_power_percent: float = 100.0
    constant_current_percent: float = 0.0
    constant_impedance_percent: float = 0.0


@dataclass(slots=True)
class Shunt(Equipment):
    """Stepped capacitor or reactor represented as a constant MVAr injection."""

    id: str = field(default_factory=lambda: new_identifier("shunt"))
    name: str = "Shunt Capacitor"
    connected_bus: str = ""
    kind: ShuntKind = ShuntKind.CAPACITOR
    reactive_power_mvar: float = 10.0
    nominal_kv: float = 230.0
    number_of_steps: int = 1
    active_steps: int = 1
    switched: bool = False

    @property
    def injection_mvar(self) -> float:
        """Return signed MVAr injection for active steps.

        Capacitors inject positive Q; reactors inject negative Q. The entered
        rating is treated as a positive nameplate magnitude.
        """

        if not self.in_service or self.active_steps <= 0 or self.number_of_steps <= 0:
            return 0.0
        fraction = min(self.active_steps, self.number_of_steps) / self.number_of_steps
        sign = 1.0 if self.kind is ShuntKind.CAPACITOR else -1.0
        return sign * abs(self.reactive_power_mvar) * fraction


@dataclass(slots=True)
class Switch(Equipment):
    """Breaker/disconnect that can remove a controlled branch from topology."""

    id: str = field(default_factory=lambda: new_identifier("switch"))
    name: str = "Circuit Breaker"
    kind: SwitchKind = SwitchKind.BREAKER
    is_closed: bool = True
    normal_closed: bool = True
    controlled_equipment_id: str = ""
    current_rating_a: float | None = None


@dataclass(slots=True)
class Measurement(Equipment):
    """Measurement definition reserved for the state-estimation phase."""

    id: str = field(default_factory=lambda: new_identifier("measurement"))
    name: str = "Measurement"
    measurement_type: MeasurementType = MeasurementType.VOLTAGE_MAGNITUDE
    value: float = 1.0
    standard_deviation: float = 0.01
    connected_bus: str = ""
    connected_branch: str = ""
    from_end: bool = True
    rejected: bool = False

    @property
    def weight(self) -> float:
        """Return the inverse variance used by weighted least squares."""

        if self.standard_deviation <= 0:
            return float("inf")
        return 1.0 / self.standard_deviation**2

