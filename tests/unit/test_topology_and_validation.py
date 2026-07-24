from power_system_studio.domain.equipment import Switch
from power_system_studio.domain.equipment import Bus, Generator, Shunt, Transformer
from power_system_studio.domain.enums import BusType
from power_system_studio.domain.validation import Severity
from power_system_studio.services.topology_service import TopologyService
from power_system_studio.services.validation_service import ValidationService


def test_open_breaker_removes_controlled_line_and_creates_island(two_bus_project) -> None:
    two_bus_project.switches.append(
        Switch(id="breaker", controlled_equipment_id="line", is_closed=False)
    )
    assert two_bus_project.active_branches() == []
    islands = TopologyService.islands(two_bus_project)
    assert len(islands) == 2
    issues = ValidationService.validate_load_flow(two_bus_project)
    assert any(issue.code == "UNSOURCED_ISLAND" for issue in issues)


def test_missing_slack_has_actionable_error(two_bus_project) -> None:
    two_bus_project.buses[0].bus_type = two_bus_project.buses[1].bus_type
    issues = ValidationService.validate_load_flow(two_bus_project)
    error = next(issue for issue in issues if issue.code == "NO_SLACK")
    assert error.severity is Severity.ERROR
    assert "External Grid" in error.suggestion


def test_external_grid_limit_ranges_must_be_ordered(two_bus_project) -> None:
    two_bus_project.external_grids[0].minimum_p_mw = 20.0
    two_bus_project.external_grids[0].maximum_p_mw = 10.0
    issues = ValidationService.validate_load_flow(two_bus_project)
    issue = next(item for item in issues if item.code == "INVALID_GRID_LIMITS")
    assert issue.severity is Severity.ERROR
    assert "minimum" in issue.message


def test_four_bus_limit_is_enforced(two_bus_project) -> None:
    two_bus_project.add_bus(Bus(name="Third"))
    two_bus_project.add_bus(Bus(name="Fourth"))
    try:
        two_bus_project.add_bus(Bus(name="Fifth"))
    except ValueError as exc:
        assert "intentionally supports at most 4 buses" in str(exc)
    else:
        raise AssertionError("A fifth bus was incorrectly accepted")


def test_line_cannot_directly_join_different_nominal_voltage_levels(two_bus_project) -> None:
    two_bus_project.buses[1].nominal_kv = 33.0
    issues = ValidationService.validate_load_flow(two_bus_project)
    issue = next(item for item in issues if item.code == "LINE_VOLTAGE_MISMATCH")
    assert issue.severity is Severity.ERROR
    assert "transformer" in issue.suggestion.lower()


def test_transformer_windings_must_match_terminal_bus_levels(two_bus_project) -> None:
    two_bus_project.lines.clear()
    two_bus_project.buses[1].nominal_kv = 33.0
    two_bus_project.transformers.append(
        Transformer(
            id="tx",
            from_bus="b1",
            to_bus="b2",
            primary_kv=230.0,
            secondary_kv=11.0,
        )
    )
    issues = ValidationService.validate_load_flow(two_bus_project)
    assert any(item.code == "TRANSFORMER_SECONDARY_MISMATCH" for item in issues)


def test_shunt_nameplate_voltage_must_match_connected_bus(two_bus_project) -> None:
    two_bus_project.shunts.append(
        Shunt(id="cap", connected_bus="b2", nominal_kv=11.0)
    )
    issues = ValidationService.validate_load_flow(two_bus_project)
    assert any(item.code == "SHUNT_VOLTAGE_MISMATCH" for item in issues)


def test_generator_only_island_is_blocked_without_slack_reference(
    two_bus_project,
) -> None:
    two_bus_project.buses[1].bus_type = BusType.PV
    two_bus_project.generators.append(
        Generator(id="gen", connected_bus="b2", active_power_mw=10.0)
    )
    two_bus_project.lines[0].in_service = False

    issues = ValidationService.validate_load_flow(two_bus_project)
    issue = next(item for item in issues if item.code == "MULTIPLE_ISLANDS")
    assert issue.severity is Severity.ERROR
    assert "slack angle reference" in issue.message
    assert "Reconnect" in issue.suggestion


def test_generator_on_pq_bus_is_rejected(two_bus_project) -> None:
    two_bus_project.generators.append(
        Generator(id="gen", connected_bus="b2", active_power_mw=10.0)
    )

    issues = ValidationService.validate_load_flow(two_bus_project)
    issue = next(item for item in issues if item.code == "GENERATOR_ON_PQ_BUS")
    assert issue.severity is Severity.ERROR
    assert "fixed-Q setpoint" in issue.message


def test_conflicting_generator_voltage_controllers_are_rejected(
    two_bus_project,
) -> None:
    two_bus_project.buses[1].bus_type = BusType.PV
    two_bus_project.generators.extend(
        [
            Generator(
                id="gen_a",
                name="Generator A",
                connected_bus="b2",
                active_power_mw=10.0,
                voltage_setpoint_pu=1.01,
            ),
            Generator(
                id="gen_b",
                name="Generator B",
                connected_bus="b2",
                active_power_mw=10.0,
                voltage_setpoint_pu=1.05,
            ),
        ]
    )

    issues = ValidationService.validate_load_flow(two_bus_project)
    issue = next(
        item
        for item in issues
        if item.code == "CONFLICTING_GENERATOR_VOLTAGE_SETPOINTS"
    )
    assert issue.severity is Severity.ERROR
    assert "Generator A=1.01 pu" in issue.message
    assert "Generator B=1.05 pu" in issue.message


def test_negative_line_resistance_is_rejected(two_bus_project) -> None:
    two_bus_project.lines[0].resistance = -0.02

    issues = ValidationService.validate_load_flow(two_bus_project)
    issue = next(
        item for item in issues if item.code == "NEGATIVE_LINE_RESISTANCE"
    )
    assert issue.severity is Severity.ERROR
    assert "create real power" in issue.message
