"""Validated entry point for numerical studies."""

from collections.abc import Callable

from power_system_studio.domain.enums import PowerFlowMethod, StudyStatus
from power_system_studio.domain.project import NetworkProject
from power_system_studio.domain.results import LoadFlowResult
from power_system_studio.domain.validation import Severity
from power_system_studio.services.project_service import ProjectService
from power_system_studio.services.validation_service import ValidationService
from power_system_studio.studies.common.network_model import build_network_case
from power_system_studio.studies.dc_power_flow import DCPowerFlowSolver
from power_system_studio.studies.load_flow.gauss_seidel import GaussSeidelSolver
from power_system_studio.studies.load_flow.newton_raphson import NewtonRaphsonSolver


class StudyService:
    """Validate, snapshot, convert, solve, and return a structured result."""

    def run_load_flow(
        self,
        project: NetworkProject,
        tolerance: float = 1e-8,
        maximum_iterations: int = 30,
        progress: Callable[[int, float], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> LoadFlowResult:
        """Backward-compatible entry point for the primary Newton-Raphson method."""

        return self.run_power_flow(
            project,
            PowerFlowMethod.NEWTON_RAPHSON,
            tolerance,
            maximum_iterations,
            progress,
            cancelled,
        )

    def run_power_flow(
        self,
        project: NetworkProject,
        method: PowerFlowMethod | str = PowerFlowMethod.NEWTON_RAPHSON,
        tolerance: float = 1e-8,
        maximum_iterations: int = 30,
        progress: Callable[[int, float], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> LoadFlowResult:
        """Run one of the implemented AC/DC power-flow methods."""

        if not isinstance(method, PowerFlowMethod):
            method = PowerFlowMethod(method)
        issues = ValidationService.validate_load_flow(project)
        errors = [issue for issue in issues if issue.severity is Severity.ERROR]
        if errors:
            messages = [
                f"{issue.code}: {issue.message}"
                + (f" Suggested action: {issue.suggestion}" if issue.suggestion else "")
                for issue in errors
            ]
            return LoadFlowResult(
                StudyStatus.INVALID,
                False,
                0,
                tolerance,
                messages=messages,
                method=method.value,
            )
        snapshot = ProjectService.snapshot(project)
        case = build_network_case(snapshot)
        if method is PowerFlowMethod.NEWTON_RAPHSON:
            solver = NewtonRaphsonSolver(tolerance, maximum_iterations)
        elif method is PowerFlowMethod.GAUSS_SEIDEL:
            solver = GaussSeidelSolver(tolerance, maximum_iterations)
        else:
            solver = DCPowerFlowSolver(tolerance)
        return solver.solve(case, progress, cancelled)
