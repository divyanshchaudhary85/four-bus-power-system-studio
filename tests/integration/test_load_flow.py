from pathlib import Path

import numpy as np
import pytest

from power_system_studio.persistence.project_serializer import ProjectSerializer
from power_system_studio.services.study_service import StudyService
from power_system_studio.studies.common.network_model import build_network_case
from power_system_studio.studies.load_flow.equations import calculate_power_injections
from power_system_studio.studies.load_flow.newton_raphson import NewtonRaphsonSolver


def test_two_bus_newton_raphson_benchmark(two_bus_project) -> None:
    result = StudyService().run_load_flow(two_bus_project)
    assert result.converged
    assert result.iterations == 4
    assert result.bus_results[1].voltage_pu == pytest.approx(0.941694, abs=1e-6)
    assert result.bus_results[1].angle_deg == pytest.approx(-5.8511, abs=1e-4)
    # I^2R loss using the solved receiving-end voltage.
    assert result.total_loss_p_mw == pytest.approx(0.654046, abs=1e-5)
    assert result.iteration_history[-1].maximum_mismatch_pu < 1e-8


@pytest.mark.parametrize(
    "filename,bus_count",
    [
        ("three_bus_generator.psstudio.json", 3),
        ("four_bus_meshed.psstudio.json", 4),
        ("four_bus_shunt_compensation.psstudio.json", 4),
        ("four_bus_state_estimation.psstudio.json", 4),
        ("four_bus_contingency.psstudio.json", 4),
        ("transformer_tap_control.psstudio.json", 2),
    ],
)
def test_shipped_benchmarks_converge(filename: str, bus_count: int) -> None:
    project = ProjectSerializer.load(Path("examples") / filename)
    result = StudyService().run_load_flow(project)
    assert result.converged, result.messages
    assert len(result.bus_results) == bus_count
    assert result.iteration_history[-1].maximum_mismatch_pu < result.tolerance
    assert result.total_loss_p_mw > 0.0


def test_deliberately_invalid_sample_is_blocked() -> None:
    project = ProjectSerializer.load(Path("examples/open_breaker_invalid.psstudio.json"))
    result = StudyService().run_load_flow(project)
    assert not result.converged
    assert result.status.value == "Invalid model"
    assert any("UNSOURCED_ISLAND" in message for message in result.messages)


def test_pv_bus_converts_to_pq_at_reactive_limit() -> None:
    project = ProjectSerializer.load(Path("examples/three_bus_generator.psstudio.json"))
    project.generators[0].minimum_q_mvar = 0.0
    project.generators[0].maximum_q_mvar = 0.0
    result = StudyService().run_load_flow(project)
    assert result.converged
    assert any("changed from PV to PQ" in message for message in result.messages)
    assert "Generator Bus" in result.iteration_history[-1].pq_buses


def test_pv_limit_decision_uses_solved_state_not_initial_angle() -> None:
    project = ProjectSerializer.load(Path("examples/three_bus_generator.psstudio.json"))
    baseline = StudyService().run_load_flow(project)

    # This deliberately poor guess creates about 92 MVAr at iteration zero,
    # above the 80 MVAr limit, even though the actual PV solution is comfortably
    # inside the generator range. It must not force a permanent PQ conversion.
    project.buses[1].initial_angle_deg = 30.0
    restarted = StudyService().run_load_flow(project)

    assert baseline.converged and restarted.converged
    assert not any("changed from PV to PQ" in message for message in restarted.messages)
    assert restarted.bus_results[1].voltage_pu == pytest.approx(
        baseline.bus_results[1].voltage_pu, abs=1e-10
    )
    assert restarted.bus_results[1].angle_deg == pytest.approx(
        baseline.bus_results[1].angle_deg, abs=1e-8
    )


def test_nonconverged_result_withholds_operational_branch_conclusions(
    two_bus_project,
) -> None:
    case = build_network_case(two_bus_project)
    result = NewtonRaphsonSolver(maximum_iterations=1).solve(case)

    assert not result.converged
    assert result.bus_results
    assert result.branch_results == []
    assert result.total_loss_p_mw == 0.0
    assert any("provisional" in message.lower() for message in result.messages)

    voltage = [bus.voltage_pu for bus in result.bus_results]
    calculated_p, calculated_q = calculate_power_injections(
        case.ybus,
        np.asarray(voltage),
        np.radians([bus.angle_deg for bus in result.bus_results]),
    )
    for index, bus in enumerate(result.bus_results):
        assert bus.injection_p_mw == pytest.approx(
            calculated_p[index] * case.project.system_base_mva
        )
        assert bus.injection_q_mvar == pytest.approx(
            calculated_q[index] * case.project.system_base_mva
        )
