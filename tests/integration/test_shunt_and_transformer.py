from pathlib import Path

from power_system_studio.persistence.project_serializer import ProjectSerializer
from power_system_studio.services.study_service import StudyService


def test_capacitor_steps_improve_remote_bus_voltage() -> None:
    project = ProjectSerializer.load(Path("examples/four_bus_shunt_compensation.psstudio.json"))
    compensated = StudyService().run_load_flow(project)
    project.shunts[0].active_steps = 0
    base_case = StudyService().run_load_flow(project)
    assert compensated.converged and base_case.converged
    assert compensated.bus_results[-1].voltage_pu > base_case.bus_results[-1].voltage_pu
    assert compensated.total_loss_p_mw < base_case.total_loss_p_mw


def test_transformer_tap_changes_load_bus_voltage() -> None:
    project = ProjectSerializer.load(Path("examples/transformer_tap_control.psstudio.json"))
    at_nominal = StudyService().run_load_flow(project)
    project.transformers[0].tap_ratio = 1.05
    raised_from_side_tap = StudyService().run_load_flow(project)
    assert at_nominal.converged and raised_from_side_tap.converged
    # Tap is on the from side, so increasing tau reduces the to-side pu voltage.
    assert raised_from_side_tap.bus_results[1].voltage_pu < at_nominal.bus_results[1].voltage_pu
