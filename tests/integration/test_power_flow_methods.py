from pathlib import Path

import pytest

from power_system_studio.domain.enums import PowerFlowMethod
from power_system_studio.persistence.project_serializer import ProjectSerializer
from power_system_studio.services.study_service import StudyService


def test_gauss_seidel_matches_newton_raphson_two_bus(two_bus_project) -> None:
    service = StudyService()
    newton = service.run_power_flow(
        two_bus_project, PowerFlowMethod.NEWTON_RAPHSON
    )
    gauss = service.run_power_flow(
        two_bus_project,
        PowerFlowMethod.GAUSS_SEIDEL,
        tolerance=1e-9,
        maximum_iterations=200,
    )
    assert newton.converged and gauss.converged
    assert gauss.method == "AC Gauss-Seidel"
    assert gauss.iterations > newton.iterations
    assert gauss.bus_results[1].voltage_pu == pytest.approx(
        newton.bus_results[1].voltage_pu, abs=2e-8
    )
    assert gauss.bus_results[1].angle_deg == pytest.approx(
        newton.bus_results[1].angle_deg, abs=2e-7
    )


def test_dc_power_flow_uses_linear_lossless_approximation(two_bus_project) -> None:
    result = StudyService().run_power_flow(
        two_bus_project, PowerFlowMethod.DC_POWER_FLOW
    )
    assert result.converged
    assert result.method == "DC Power Flow"
    assert result.iterations == 1
    assert result.bus_results[1].voltage_pu == 1.0
    assert result.bus_results[1].angle_deg == pytest.approx(-5.729578, abs=1e-6)
    assert result.branch_results[0].from_p_mw == pytest.approx(50.0)
    assert result.total_loss_p_mw == 0.0
    assert any("resistance/losses" in message for message in result.messages)


def test_gauss_seidel_pv_limit_check_waits_for_a_solved_state() -> None:
    project = ProjectSerializer.load(Path("examples/three_bus_generator.psstudio.json"))
    baseline = StudyService().run_power_flow(
        project,
        PowerFlowMethod.GAUSS_SEIDEL,
        tolerance=1e-9,
        maximum_iterations=300,
    )
    project.buses[1].initial_angle_deg = 30.0
    restarted = StudyService().run_power_flow(
        project,
        PowerFlowMethod.GAUSS_SEIDEL,
        tolerance=1e-9,
        maximum_iterations=300,
    )

    assert baseline.converged and restarted.converged
    assert not any("changed from PV to PQ" in message for message in restarted.messages)
    assert restarted.bus_results[1].voltage_pu == pytest.approx(
        baseline.bus_results[1].voltage_pu, abs=1e-10
    )
    assert restarted.bus_results[1].angle_deg == pytest.approx(
        baseline.bus_results[1].angle_deg, abs=1e-6
    )


def test_gauss_seidel_enforces_a_true_solved_pv_q_violation() -> None:
    project = ProjectSerializer.load(Path("examples/three_bus_generator.psstudio.json"))
    project.generators[0].minimum_q_mvar = 0.0
    project.generators[0].maximum_q_mvar = 0.0

    result = StudyService().run_power_flow(
        project,
        PowerFlowMethod.GAUSS_SEIDEL,
        tolerance=1e-8,
        maximum_iterations=300,
    )

    assert result.converged
    assert any("changed from PV to PQ" in message for message in result.messages)
    assert "Generator Bus" in result.iteration_history[-1].pq_buses


@pytest.mark.parametrize("method", list(PowerFlowMethod))
def test_every_exposed_method_returns_its_identity(two_bus_project, method) -> None:
    maximum_iterations = 200 if method is PowerFlowMethod.GAUSS_SEIDEL else 30
    result = StudyService().run_power_flow(
        two_bus_project, method, maximum_iterations=maximum_iterations
    )
    assert result.converged
    assert result.method == method.value
