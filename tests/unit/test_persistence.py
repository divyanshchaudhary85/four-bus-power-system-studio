from power_system_studio.persistence.project_serializer import ProjectSerializer


def test_project_round_trip_preserves_equipment_and_enums(two_bus_project, tmp_path) -> None:
    path = tmp_path / "case.psstudio.json"
    ProjectSerializer.save(two_bus_project, path)
    restored = ProjectSerializer.load(path)
    assert restored.name == two_bus_project.name
    assert restored.buses[0].bus_type == two_bus_project.buses[0].bus_type
    assert restored.lines[0].reactance == two_bus_project.lines[0].reactance
    assert restored.loads[0].active_power_mw == 50.0

