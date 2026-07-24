from pathlib import Path

from power_system_studio.persistence.project_serializer import ProjectSerializer
from power_system_studio.services.education_service import explain_load_flow
from power_system_studio.services.study_service import StudyService
from power_system_studio.ui.educational_content import COMPONENT_LESSONS


def test_every_draggable_component_has_substantive_student_guidance() -> None:
    expected = {
        "Bus",
        "ExternalGrid",
        "Generator",
        "Line",
        "Transformer",
        "Load",
        "Capacitor",
        "Reactor",
        "Breaker",
        "Disconnect",
    }
    assert set(COMPONENT_LESSONS) == expected
    for lesson in COMPONENT_LESSONS.values():
        assert len(lesson.role) > 60
        assert len(lesson.grid_effect) > 60
        assert lesson.drop_instruction
        assert lesson.watch_for


def test_load_flow_narrative_uses_actual_solved_values(two_bus_project) -> None:
    result = StudyService().run_load_flow(two_bus_project)
    narrative = explain_load_flow(two_bus_project, result)
    assert result.converged
    assert "50.000 MW" in narrative.html
    assert f"{result.total_loss_p_mw:.6f} MW" in narrative.html
    assert "Load" in narrative.takeaway
    assert "Newton" in narrative.html
    assert "power that" in narrative.html


def test_invalid_case_explains_why_no_state_exists() -> None:
    project = ProjectSerializer.load(Path("examples/open_breaker_invalid.psstudio.json"))
    result = StudyService().run_load_flow(project)
    narrative = explain_load_flow(project, result)
    assert not result.converged
    assert "no solved grid state" in narrative.html
    assert "UNSOURCED_ISLAND" in narrative.html
    assert "open switches" in narrative.html

