"""Structured solver outputs consumed by UI, exports, and tests."""

from dataclasses import dataclass, field

from power_system_studio.domain.enums import StudyStatus


@dataclass(slots=True)
class IterationRecord:
    iteration: int
    maximum_mismatch_pu: float
    pv_buses: tuple[str, ...] = ()
    pq_buses: tuple[str, ...] = ()
    note: str = ""


@dataclass(slots=True)
class BusResult:
    bus_id: str
    bus_name: str
    voltage_pu: float
    angle_deg: float
    injection_p_mw: float
    injection_q_mvar: float
    voltage_violation: bool = False


@dataclass(slots=True)
class BranchResult:
    branch_id: str
    branch_name: str
    from_bus: str
    to_bus: str
    from_p_mw: float
    from_q_mvar: float
    to_p_mw: float
    to_q_mvar: float
    loss_p_mw: float
    loss_q_mvar: float
    loading_percent: float
    overloaded: bool = False


@dataclass(slots=True)
class LoadFlowResult:
    status: StudyStatus
    converged: bool
    iterations: int
    tolerance: float
    bus_results: list[BusResult] = field(default_factory=list)
    branch_results: list[BranchResult] = field(default_factory=list)
    iteration_history: list[IterationRecord] = field(default_factory=list)
    total_loss_p_mw: float = 0.0
    total_loss_q_mvar: float = 0.0
    messages: list[str] = field(default_factory=list)
    ybus: list[list[complex]] = field(default_factory=list)
    method: str = "AC Newton-Raphson"
