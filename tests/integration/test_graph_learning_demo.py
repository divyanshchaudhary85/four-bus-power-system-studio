from pathlib import Path

from power_system_studio.domain.enums import PowerFlowMethod
from power_system_studio.services.graph_learning_service import (
    graph_learning_explanation,
)
from power_system_studio.services.project_service import ProjectService
from power_system_studio.services.study_service import StudyService
from power_system_studio.services.validation_service import ValidationService


def test_multi_voltage_graph_demo_validates_solves_and_explains() -> None:
    sample = Path(__file__).resolve().parents[2] / "examples" / "graph_learning_grid_demo.psstudio.json"
    project = ProjectService.load(sample)
    assert ValidationService.validate_load_flow(project) == []

    result = StudyService().run_power_flow(
        project, PowerFlowMethod.NEWTON_RAPHSON
    )
    assert result.converged
    assert len(result.bus_results) == 4
    assert min(item.voltage_pu for item in result.bus_results) > 0.95

    html = graph_learning_explanation(project, result)
    assert "buses are nodes" in html
    assert "230/115 kV Transformer" in html
    assert "physics-generated labels" in html
    assert "no Pravah proprietary code" in html

