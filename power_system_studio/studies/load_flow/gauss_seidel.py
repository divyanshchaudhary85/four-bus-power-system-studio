"""Educational sequential Gauss-Seidel AC power-flow solver."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from power_system_studio.domain.enums import BusType, StudyStatus
from power_system_studio.domain.results import IterationRecord, LoadFlowResult
from power_system_studio.studies.common.network_model import NetworkCase
from power_system_studio.studies.load_flow.equations import calculate_power_injections
from power_system_studio.studies.load_flow.newton_raphson import NewtonRaphsonSolver
from power_system_studio.studies.load_flow.result_builder import build_ac_result

ProgressCallback = Callable[[int, float], None]
CancelCallback = Callable[[], bool]


class GaussSeidelSolver:
    """Solve AC power flow by updating one bus voltage at a time.

    This method is included for education and method comparison. It generally
    requires more iterations and is less robust than Newton-Raphson.
    """

    def __init__(self, tolerance: float = 1e-8, maximum_iterations: int = 100):
        if tolerance <= 0 or maximum_iterations <= 0:
            raise ValueError("Tolerance and maximum iterations must be positive.")
        self.tolerance = tolerance
        self.maximum_iterations = maximum_iterations

    def solve(
        self,
        case: NetworkCase,
        progress: ProgressCallback | None = None,
        cancelled: CancelCallback | None = None,
    ) -> LoadFlowResult:
        voltage_complex = case.voltage_initial * np.exp(1j * case.angle_initial_rad)
        q_specified = case.specified_q_pu.copy()
        bus_types = list(case.bus_types)
        history: list[IterationRecord] = []
        messages = [
            f"Starting sequential Gauss-Seidel AC load flow on {len(case.bus_ids)} buses.",
            "Each sweep updates one non-slack bus using the newest available neighboring voltages.",
            f"Tolerance={self.tolerance:.3e} pu; maximum sweeps={self.maximum_iterations}.",
        ]
        converged = False
        p_calculated = np.zeros(len(voltage_complex))
        q_calculated = np.zeros(len(voltage_complex))

        for iteration in range(self.maximum_iterations + 1):
            if cancelled and cancelled():
                messages.append("Calculation cancelled by the user.")
                return LoadFlowResult(
                    StudyStatus.CANCELLED,
                    False,
                    iteration,
                    self.tolerance,
                    iteration_history=history,
                    messages=messages,
                    ybus=case.ybus.tolist(),
                    method="AC Gauss-Seidel",
                )

            magnitude = np.abs(voltage_complex)
            angle = np.angle(voltage_complex)
            p_calculated, q_calculated = calculate_power_injections(
                case.ybus, magnitude, angle
            )
            slack = [i for i, kind in enumerate(bus_types) if kind is BusType.SLACK]
            non_slack = [i for i in range(len(bus_types)) if i not in slack]
            pq = [i for i, kind in enumerate(bus_types) if kind is BusType.PQ]
            pv = [i for i, kind in enumerate(bus_types) if kind is BusType.PV]
            mismatch = np.concatenate(
                [
                    case.specified_p_pu[non_slack] - p_calculated[non_slack],
                    q_specified[pq] - q_calculated[pq],
                ]
            )
            maximum_mismatch = float(np.max(np.abs(mismatch))) if mismatch.size else 0.0
            limit_notes: list[str] = []

            # As in Newton-Raphson, generator Q is meaningful for limit
            # enforcement only after the present PV/PQ model has converged.
            # Checking an early Gauss-Seidel sweep would make the final bus type
            # depend on the user's starting angle rather than the solved state.
            if maximum_mismatch < self.tolerance:
                limit_notes = NewtonRaphsonSolver._enforce_pv_reactive_limits(
                    case, bus_types, q_specified, q_calculated
                )
                if limit_notes:
                    messages.extend(limit_notes)
                    slack = [
                        i
                        for i, kind in enumerate(bus_types)
                        if kind is BusType.SLACK
                    ]
                    non_slack = [
                        i for i in range(len(bus_types)) if i not in slack
                    ]
                    pq = [
                        i
                        for i, kind in enumerate(bus_types)
                        if kind is BusType.PQ
                    ]
                    pv = [
                        i
                        for i, kind in enumerate(bus_types)
                        if kind is BusType.PV
                    ]
                    mismatch = np.concatenate(
                        [
                            case.specified_p_pu[non_slack]
                            - p_calculated[non_slack],
                            q_specified[pq] - q_calculated[pq],
                        ]
                    )
                    maximum_mismatch = (
                        float(np.max(np.abs(mismatch)))
                        if mismatch.size
                        else 0.0
                    )
            history.append(
                IterationRecord(
                    iteration,
                    maximum_mismatch,
                    tuple(case.bus_names[i] for i in pv),
                    tuple(case.bus_names[i] for i in pq),
                    "; ".join(limit_notes),
                )
            )
            if progress:
                progress(iteration, maximum_mismatch)
            if maximum_mismatch < self.tolerance and not limit_notes:
                converged = True
                messages.append(
                    f"Converged in {iteration} Gauss-Seidel sweeps; maximum mismatch={maximum_mismatch:.3e} pu."
                )
                break
            if iteration == self.maximum_iterations:
                break

            for index in non_slack:
                diagonal = case.ybus[index, index]
                if abs(diagonal) <= 1e-14:
                    messages.append(
                        f"Bus {case.bus_names[index]} has zero self-admittance. Check its electrical connections."
                    )
                    return self._result(
                        case,
                        voltage_complex,
                        p_calculated,
                        q_calculated,
                        history,
                        messages,
                        False,
                        iteration,
                    )
                other_current = case.ybus[index, :] @ voltage_complex
                other_current -= diagonal * voltage_complex[index]
                if bus_types[index] is BusType.PV:
                    current_injection = case.ybus[index, :] @ voltage_complex
                    q_for_update = float(
                        (voltage_complex[index] * np.conj(current_injection)).imag
                    )
                else:
                    q_for_update = q_specified[index]
                specified_power = complex(
                    case.specified_p_pu[index], q_for_update
                )
                candidate = (
                    np.conj(specified_power / voltage_complex[index]) - other_current
                ) / diagonal
                if bus_types[index] is BusType.PV:
                    candidate = case.voltage_initial[index] * np.exp(1j * np.angle(candidate))
                voltage_complex[index] = candidate

            if (
                not np.all(np.isfinite(voltage_complex))
                or np.any(np.abs(voltage_complex) < 0.05)
            ):
                messages.append(
                    "Gauss-Seidel produced a non-physical voltage. The case may be too stressed for this method; try Newton-Raphson."
                )
                return self._result(
                    case,
                    voltage_complex,
                    p_calculated,
                    q_calculated,
                    history,
                    messages,
                    False,
                    iteration + 1,
                )

        if not converged:
            messages.append(
                f"Gauss-Seidel did not converge after {self.maximum_iterations} sweeps. "
                "This slower educational method may need more sweeps or a less stressed initial case."
            )
        magnitude = np.abs(voltage_complex)
        angle = np.angle(voltage_complex)
        p_calculated, q_calculated = calculate_power_injections(
            case.ybus, magnitude, angle
        )
        return self._result(
            case,
            voltage_complex,
            p_calculated,
            q_calculated,
            history,
            messages,
            converged,
            history[-1].iteration if history else 0,
        )

    def _result(
        self,
        case: NetworkCase,
        voltage_complex: np.ndarray,
        p_calculated: np.ndarray,
        q_calculated: np.ndarray,
        history: list[IterationRecord],
        messages: list[str],
        converged: bool,
        iterations: int,
    ) -> LoadFlowResult:
        return build_ac_result(
            case,
            np.abs(voltage_complex),
            np.angle(voltage_complex),
            p_calculated,
            q_calculated,
            history,
            messages,
            converged,
            iterations,
            self.tolerance,
            "AC Gauss-Seidel",
        )
