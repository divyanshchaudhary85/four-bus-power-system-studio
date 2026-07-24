"""Shared AC result assembly for iterative load-flow methods."""

from __future__ import annotations

import numpy as np

from power_system_studio.domain.enums import StudyStatus
from power_system_studio.domain.results import BusResult, IterationRecord, LoadFlowResult
from power_system_studio.studies.common.network_model import NetworkCase
from power_system_studio.studies.load_flow.branch_flows import calculate_branch_results
from power_system_studio.studies.load_flow.equations import calculate_power_injections


def build_ac_result(
    case: NetworkCase,
    voltage: np.ndarray,
    angle: np.ndarray,
    p_calculated: np.ndarray,
    q_calculated: np.ndarray,
    history: list[IterationRecord],
    messages: list[str],
    converged: bool,
    iterations: int,
    tolerance: float,
    method: str,
) -> LoadFlowResult:
    """Convert solved per-unit arrays to engineering-unit result records."""

    base = case.project.system_base_mva
    finite_state = bool(
        np.all(np.isfinite(voltage))
        and np.all(np.isfinite(angle))
        and np.all(voltage > 0.0)
    )
    if finite_state:
        # Always derive injections from the exact voltage state returned. This
        # prevents a failed last update from being paired with stale P/Q arrays.
        p_calculated, q_calculated = calculate_power_injections(
            case.ybus, voltage, angle
        )
    bus_results: list[BusResult] = []
    for index, bus_id in enumerate(case.bus_ids if finite_state else []):
        bus = case.project.bus_by_id(bus_id)
        assert bus is not None
        bus_results.append(
            BusResult(
                bus_id,
                bus.name,
                float(voltage[index]),
                float(np.degrees(angle[index])),
                float(p_calculated[index] * base),
                float(q_calculated[index] * base),
                bool(
                    voltage[index] < bus.minimum_voltage_pu
                    or voltage[index] > bus.maximum_voltage_pu
                ),
            )
        )
    # Loading and losses are operational conclusions, so suppress them when
    # the nonlinear equations did not converge. The UI may still show the
    # finite last-iterate bus state, clearly marked as provisional.
    branch_results = (
        calculate_branch_results(case, voltage, angle)
        if converged and finite_state
        else []
    )
    if not converged and finite_state:
        messages.append(
            "Last-iterate bus values are provisional. Branch flows, losses, "
            "loadings, and limit conclusions are withheld until convergence."
        )
    return LoadFlowResult(
        status=StudyStatus.CONVERGED if converged else StudyStatus.NOT_CONVERGED,
        converged=converged,
        iterations=iterations,
        tolerance=tolerance,
        bus_results=bus_results,
        branch_results=branch_results,
        iteration_history=history,
        total_loss_p_mw=sum(item.loss_p_mw for item in branch_results),
        total_loss_q_mvar=sum(item.loss_q_mvar for item in branch_results),
        messages=messages,
        ybus=case.ybus.tolist(),
        method=method,
    )
