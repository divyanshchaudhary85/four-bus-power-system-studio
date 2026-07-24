"""Full polar Newton-Raphson AC power flow for networks up to four buses."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from power_system_studio.domain.enums import BusType, StudyStatus
from power_system_studio.domain.results import IterationRecord, LoadFlowResult
from power_system_studio.studies.common.network_model import NetworkCase
from power_system_studio.studies.load_flow.branch_flows import calculate_branch_results
from power_system_studio.studies.load_flow.equations import (
    build_jacobian,
    calculate_power_injections,
)
from power_system_studio.studies.load_flow.result_builder import build_ac_result

ProgressCallback = Callable[[int, float], None]
CancelCallback = Callable[[], bool]


class NewtonRaphsonSolver:
    """Solve nonlinear AC nodal balance with an analytical Jacobian."""

    def __init__(self, tolerance: float = 1e-8, maximum_iterations: int = 30):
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
        """Run load flow without mutating the input project or any GUI object."""

        voltage = case.voltage_initial.copy()
        angle = case.angle_initial_rad.copy()
        q_specified = case.specified_q_pu.copy()
        bus_types = list(case.bus_types)
        history: list[IterationRecord] = []
        messages = [
            f"Starting polar Newton-Raphson load flow on {len(case.bus_ids)} buses.",
            f"Tolerance={self.tolerance:.3e} pu; maximum iterations={self.maximum_iterations}.",
        ]
        converged = False
        p_calculated = np.zeros(len(voltage))
        q_calculated = np.zeros(len(voltage))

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
                )

            p_calculated, q_calculated = calculate_power_injections(case.ybus, voltage, angle)
            slack = [i for i, kind in enumerate(bus_types) if kind is BusType.SLACK]
            non_slack = [i for i in range(len(bus_types)) if i not in slack]
            pq = [i for i, kind in enumerate(bus_types) if kind is BusType.PQ]
            pv = [i for i, kind in enumerate(bus_types) if kind is BusType.PV]
            mismatch = np.concatenate(
                [case.specified_p_pu[non_slack] - p_calculated[non_slack], q_specified[pq] - q_calculated[pq]]
            )
            maximum_mismatch = float(np.max(np.abs(mismatch))) if mismatch.size else 0.0
            limit_notes: list[str] = []

            # Reactive limits are an outer constraint check, not part of the
            # unconverged Newton trajectory.  Testing them against an arbitrary
            # initial guess can falsely and irreversibly convert a healthy PV
            # bus to PQ.  First balance the current bus-type model; only then
            # inspect generator Q, clamp true violations, and continue solving
            # from this converged state with the affected buses represented as
            # PQ buses.
            if maximum_mismatch < self.tolerance:
                limit_notes = self._enforce_pv_reactive_limits(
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
            note = "; ".join(limit_notes)
            history.append(
                IterationRecord(
                    iteration,
                    maximum_mismatch,
                    tuple(case.bus_names[i] for i in pv),
                    tuple(case.bus_names[i] for i in pq),
                    note,
                )
            )
            if progress:
                progress(iteration, maximum_mismatch)
            if maximum_mismatch < self.tolerance and not limit_notes:
                converged = True
                messages.append(f"Converged in {iteration} iterations; maximum mismatch={maximum_mismatch:.3e} pu.")
                break
            if iteration == self.maximum_iterations:
                break

            jacobian = build_jacobian(
                case.ybus,
                voltage,
                angle,
                p_calculated,
                q_calculated,
                non_slack,
                pq,
            )
            try:
                correction = np.linalg.solve(jacobian, mismatch)
            except np.linalg.LinAlgError as exc:
                messages.append(
                    "The Newton-Raphson Jacobian is singular. Check for an island, "
                    "a zero-impedance branch, or a bus not electrically connected to the slack source."
                )
                return self._result(case, voltage, angle, p_calculated, q_calculated, history, messages, False, iteration)
            angle[non_slack] += correction[: len(non_slack)]
            voltage[pq] += correction[len(non_slack) :]
            if np.any(voltage <= 0) or not np.all(np.isfinite(voltage)):
                messages.append("The voltage update became non-physical. Review loading, branch impedances, and the initial voltage guess.")
                return self._result(case, voltage, angle, p_calculated, q_calculated, history, messages, False, iteration + 1)

        if not converged:
            messages.append(
                f"Did not converge after {self.maximum_iterations} iterations. "
                "Try a better initial voltage, reduce loading, or inspect weak/high-impedance connections."
            )
        p_calculated, q_calculated = calculate_power_injections(case.ybus, voltage, angle)
        return self._result(
            case,
            voltage,
            angle,
            p_calculated,
            q_calculated,
            history,
            messages,
            converged,
            history[-1].iteration if history else 0,
        )

    @staticmethod
    def _enforce_pv_reactive_limits(
        case: NetworkCase,
        bus_types: list[BusType],
        q_specified: np.ndarray,
        q_calculated: np.ndarray,
    ) -> list[str]:
        notes: list[str] = []
        base = case.project.system_base_mva
        for index, kind in enumerate(bus_types):
            if kind is not BusType.PV or not case.has_generator[index]:
                continue
            q_generator = (
                q_calculated[index] * base
                + case.load_q_mvar[index]
                - case.shunt_q_mvar[index]
            )
            minimum = case.generator_q_min_mvar[index]
            maximum = case.generator_q_max_mvar[index]
            if q_generator < minimum or q_generator > maximum:
                clamped = min(max(q_generator, minimum), maximum)
                # Net specified injection = clamped generation + shunt - load.
                q_specified[index] = (
                    clamped + case.shunt_q_mvar[index] - case.load_q_mvar[index]
                ) / base
                bus_types[index] = BusType.PQ
                notes.append(
                    f"{case.bus_names[index]} changed from PV to PQ because calculated generator Q "
                    f"{q_generator:.3f} MVAr exceeded [{minimum:.3f}, {maximum:.3f}] MVAr; "
                    f"Q was fixed at {clamped:.3f} MVAr."
                )
        return notes

    def _result(
        self,
        case: NetworkCase,
        voltage: np.ndarray,
        angle: np.ndarray,
        p_calculated: np.ndarray,
        q_calculated: np.ndarray,
        history: list[IterationRecord],
        messages: list[str],
        converged: bool,
        iterations: int,
    ) -> LoadFlowResult:
        return build_ac_result(
            case,
            voltage,
            angle,
            p_calculated,
            q_calculated,
            history,
            messages,
            converged,
            iterations,
            self.tolerance,
            "AC Newton-Raphson",
        )
