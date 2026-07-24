"""Pre-study engineering validation with actionable diagnostics."""

from __future__ import annotations

from power_system_studio.app.configuration import MAX_BUSES
from power_system_studio.domain.equipment import Generator
from power_system_studio.domain.enums import BusType
from power_system_studio.domain.project import NetworkProject
from power_system_studio.domain.validation import Severity, ValidationIssue
from power_system_studio.services.topology_service import TopologyService


class ValidationService:
    """Validate data and topology before a numerical study starts."""

    @classmethod
    def validate_load_flow(cls, project: NetworkProject) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if not project.buses:
            issues.append(cls._error("NO_BUSES", "The model has no buses.", suggestion="Add a bus from the component palette."))
            return issues
        if len(project.buses) > MAX_BUSES:
            issues.append(cls._error("BUS_LIMIT", f"The educational edition supports at most {MAX_BUSES} buses."))
        if project.system_base_mva <= 0:
            issues.append(cls._error("INVALID_BASE", "System MVA base must be greater than zero."))

        identifiers = [item.id for item in project.all_equipment()]
        for duplicate in sorted({item for item in identifiers if identifiers.count(item) > 1}):
            issues.append(cls._error("DUPLICATE_ID", f"Identifier '{duplicate}' is used more than once.", duplicate))

        active_buses = {bus.id: bus for bus in project.buses if bus.in_service}
        for bus in project.buses:
            if not bus.in_service:
                continue
            if bus.nominal_kv <= 0 or bus.base_mva <= 0 or bus.initial_voltage_pu <= 0:
                issues.append(cls._error("INVALID_VOLTAGE_BASE", f"{bus.name} requires positive nominal kV, base MVA, and initial voltage.", bus.id))
            if bus.minimum_voltage_pu <= 0 or bus.minimum_voltage_pu >= bus.maximum_voltage_pu:
                issues.append(cls._error("INVALID_VOLTAGE_LIMITS", f"{bus.name} voltage limits must be positive with minimum below maximum.", bus.id))
        slack_buses = [bus for bus in active_buses.values() if bus.bus_type is BusType.SLACK]
        if len(slack_buses) == 0:
            issues.append(cls._error("NO_SLACK", "No in-service slack bus is defined.", suggestion="Set one bus to Slack and connect an External Grid."))
        elif len(slack_buses) > 1:
            issues.append(cls._error("MULTIPLE_SLACK", "More than one in-service slack bus is defined; this solver supports exactly one."))

        active_grids = [grid for grid in project.external_grids if grid.in_service]
        if not active_grids:
            issues.append(cls._error("NO_SOURCE", "No in-service External Grid is connected.", suggestion="Add an External Grid to the slack bus."))
        elif len(active_grids) > 1:
            issues.append(cls._error("MULTIPLE_GRIDS", "Phase 1 supports one in-service External Grid/slack source configuration."))
        for grid in active_grids:
            cls._check_bus_reference(issues, grid.id, grid.name, grid.connected_bus, active_buses)
            bus = active_buses.get(grid.connected_bus)
            if bus and bus.bus_type is not BusType.SLACK:
                issues.append(cls._error("GRID_NOT_SLACK", f"{grid.name} is connected to {bus.name}, but that bus is not type Slack.", grid.id, "Change the bus type to Slack or move the grid."))
            if grid.voltage_pu <= 0 or grid.short_circuit_mva <= 0 or grid.x_over_r <= 0:
                issues.append(cls._error("INVALID_GRID", f"{grid.name} requires positive voltage, short-circuit strength, and X/R ratio.", grid.id))
            if (
                grid.minimum_p_mw > grid.maximum_p_mw
                or grid.minimum_q_mvar > grid.maximum_q_mvar
            ):
                issues.append(
                    cls._error(
                        "INVALID_GRID_LIMITS",
                        f"{grid.name} has a minimum power limit greater than its maximum.",
                        grid.id,
                        "Set each minimum P/Q limit below or equal to its matching maximum.",
                    )
                )

        for item in [*project.generators, *project.loads, *project.shunts]:
            if item.in_service:
                cls._check_bus_reference(issues, item.id, item.name, item.connected_bus, active_buses)

        active_generators_by_bus: dict[str, list[Generator]] = {}
        for generator in project.generators:
            if generator.minimum_p_mw > generator.maximum_p_mw or generator.minimum_q_mvar > generator.maximum_q_mvar:
                issues.append(cls._error("INVALID_GENERATOR_LIMITS", f"{generator.name} has a minimum limit greater than its maximum limit.", generator.id))
            if generator.in_service and not (generator.minimum_p_mw <= generator.active_power_mw <= generator.maximum_p_mw):
                issues.append(cls._error("GENERATOR_P_LIMIT", f"{generator.name} active-power setpoint is outside its minimum/maximum limits.", generator.id))
            if not generator.in_service:
                continue
            bus = active_buses.get(generator.connected_bus)
            if bus is None:
                continue
            active_generators_by_bus.setdefault(bus.id, []).append(generator)
            if bus.bus_type is BusType.PQ:
                issues.append(
                    cls._error(
                        "GENERATOR_ON_PQ_BUS",
                        f"{generator.name} is connected to PQ bus {bus.name}, but the current generator model has no fixed-Q setpoint.",
                        generator.id,
                        "Change the bus to PV so the generator controls voltage, connect it to the slack bus, or remove the generator.",
                    )
                )

        generator_buses = {
            generator.connected_bus for generator in project.generators if generator.in_service
        }
        for bus in active_buses.values():
            if bus.bus_type is BusType.PV and bus.id not in generator_buses:
                issues.append(cls._error("PV_WITHOUT_GENERATOR", f"{bus.name} is type PV but has no in-service generator to control voltage.", bus.id))
            controllers = active_generators_by_bus.get(bus.id, [])
            if bus.bus_type is BusType.PV and len(controllers) > 1:
                reference = controllers[0].voltage_setpoint_pu
                if any(
                    abs(generator.voltage_setpoint_pu - reference) > 1e-6
                    for generator in controllers[1:]
                ):
                    settings = ", ".join(
                        f"{generator.name}={generator.voltage_setpoint_pu:g} pu"
                        for generator in controllers
                    )
                    issues.append(
                        cls._error(
                            "CONFLICTING_GENERATOR_VOLTAGE_SETPOINTS",
                            f"{bus.name} has multiple active voltage controllers with different setpoints: {settings}.",
                            bus.id,
                            "Use one generator voltage controller or give every generator on this PV bus the same voltage setpoint.",
                        )
                    )

        for shunt in project.shunts:
            if shunt.in_service and (
                shunt.reactive_power_mvar < 0
                or shunt.number_of_steps <= 0
                or shunt.active_steps < 0
                or shunt.active_steps > shunt.number_of_steps
            ):
                issues.append(cls._error("INVALID_SHUNT_STEPS", f"{shunt.name} requires a non-negative MVAr magnitude and active steps between zero and the number of steps.", shunt.id))
            bus = active_buses.get(shunt.connected_bus)
            if (
                shunt.in_service
                and bus
                and not cls._voltages_match(shunt.nominal_kv, bus.nominal_kv)
            ):
                issues.append(
                    cls._error(
                        "SHUNT_VOLTAGE_MISMATCH",
                        f"{shunt.name} is rated {shunt.nominal_kv:g} kV but is connected to {bus.name} at {bus.nominal_kv:g} kV.",
                        shunt.id,
                        "Match the shunt nominal voltage to its connected bus before calculating its effect.",
                    )
                )

        for branch in [*project.lines, *project.transformers]:
            if not branch.in_service:
                continue
            cls._check_bus_reference(issues, branch.id, branch.name, branch.from_bus, active_buses, "from")
            cls._check_bus_reference(issues, branch.id, branch.name, branch.to_bus, active_buses, "to")
            if branch.from_bus and branch.from_bus == branch.to_bus:
                issues.append(cls._error("SELF_LOOP", f"{branch.name} connects a bus to itself.", branch.id, "Choose two different terminal buses."))

        for line in project.lines:
            if line.in_service and line.resistance < 0:
                issues.append(
                    cls._error(
                        "NEGATIVE_LINE_RESISTANCE",
                        f"{line.name} has negative series resistance, which would make the branch create real power.",
                        line.id,
                        "Enter a non-negative resistance. Model series compensation through reactance or dedicated equipment.",
                    )
                )
            if line.in_service and abs(line.resistance) + abs(line.reactance) <= 1e-12:
                issues.append(cls._error("ZERO_IMPEDANCE", f"{line.name} has zero series impedance, which makes Y-bus singular or ill-conditioned.", line.id))
            if line.in_service and line.mva_rating <= 0:
                issues.append(cls._error("INVALID_RATING", f"{line.name} must have a positive MVA rating.", line.id))
            from_bus = active_buses.get(line.from_bus)
            to_bus = active_buses.get(line.to_bus)
            if (
                line.in_service
                and from_bus
                and to_bus
                and not cls._voltages_match(from_bus.nominal_kv, to_bus.nominal_kv)
            ):
                issues.append(
                    cls._error(
                        "LINE_VOLTAGE_MISMATCH",
                        f"{line.name} directly joins {from_bus.nominal_kv:g} kV and {to_bus.nominal_kv:g} kV buses.",
                        line.id,
                        "Use equal bus voltage levels for a line, or replace it with a transformer.",
                    )
                )

        for transformer in project.transformers:
            if not transformer.in_service:
                continue
            if transformer.impedance_percent <= 0 or transformer.mva_rating <= 0:
                issues.append(cls._error("INVALID_TRANSFORMER", f"{transformer.name} requires positive impedance and MVA rating.", transformer.id))
            if transformer.primary_kv <= 0 or transformer.secondary_kv <= 0 or transformer.x_over_r <= 0:
                issues.append(cls._error("INVALID_TRANSFORMER_BASE", f"{transformer.name} requires positive winding kV values and X/R ratio.", transformer.id))
            if transformer.tap_ratio <= 0 or not (transformer.minimum_tap <= transformer.tap_ratio <= transformer.maximum_tap):
                issues.append(cls._error("INVALID_TAP", f"{transformer.name} tap ratio must be positive and within its min/max range.", transformer.id))
            from_bus = active_buses.get(transformer.from_bus)
            to_bus = active_buses.get(transformer.to_bus)
            if from_bus and not cls._voltages_match(
                transformer.primary_kv, from_bus.nominal_kv
            ):
                issues.append(
                    cls._error(
                        "TRANSFORMER_PRIMARY_MISMATCH",
                        f"{transformer.name} primary is {transformer.primary_kv:g} kV but its from bus is {from_bus.nominal_kv:g} kV.",
                        transformer.id,
                        "Match the transformer primary nameplate voltage to the from-bus nominal voltage.",
                    )
                )
            if to_bus and not cls._voltages_match(
                transformer.secondary_kv, to_bus.nominal_kv
            ):
                issues.append(
                    cls._error(
                        "TRANSFORMER_SECONDARY_MISMATCH",
                        f"{transformer.name} secondary is {transformer.secondary_kv:g} kV but its to bus is {to_bus.nominal_kv:g} kV.",
                        transformer.id,
                        "Match the transformer secondary nameplate voltage to the to-bus nominal voltage.",
                    )
                )

        equipment_ids = set(identifiers)
        for switch in project.switches:
            if switch.in_service and switch.controlled_equipment_id not in equipment_ids:
                issues.append(cls._error("INVALID_SWITCH_TARGET", f"{switch.name} does not reference existing controlled equipment.", switch.id))

        if not any(issue.severity is Severity.ERROR for issue in issues):
            islands = TopologyService.islands(project)
            for island in islands:
                names = ", ".join(active_buses[bus_id].name for bus_id in island.bus_ids)
                if not island.has_source:
                    issues.append(cls._error("UNSOURCED_ISLAND", f"Island [{names}] has no in-service source. An open switch or missing branch may have isolated it.", suggestion="Close the relevant switch, reconnect the branch, or add a source."))
            if len(islands) > 1:
                groups = "; ".join(
                    "["
                    + ", ".join(
                        active_buses[bus_id].name for bus_id in island.bus_ids
                    )
                    + "]"
                    for island in islands
                )
                issues.append(
                    cls._error(
                        "MULTIPLE_ISLANDS",
                        "The network contains multiple electrical islands "
                        f"{groups}. The current solver has one slack angle reference "
                        "and cannot solve a separate generator-only island.",
                        suggestion="Reconnect every active bus to the slack-bus island or take the isolated equipment out of service.",
                    )
                )
        return issues

    @staticmethod
    def _check_bus_reference(
        issues: list[ValidationIssue],
        equipment_id: str,
        equipment_name: str,
        bus_id: str,
        active_buses: dict[str, object],
        terminal: str = "connected",
    ) -> None:
        if not bus_id or bus_id not in active_buses:
            issues.append(ValidationService._error("MISSING_BUS_REFERENCE", f"{equipment_name} has no valid in-service {terminal} bus.", equipment_id, "Select an in-service bus in the property editor."))

    @staticmethod
    def _error(code: str, message: str, equipment_id: str = "", suggestion: str = "") -> ValidationIssue:
        return ValidationIssue(code, Severity.ERROR, message, equipment_id, suggestion)

    @staticmethod
    def _voltages_match(first_kv: float, second_kv: float) -> bool:
        """Treat nameplate voltage levels within one percent as equivalent."""

        reference = max(abs(first_kv), abs(second_kv), 1e-9)
        return abs(first_kv - second_kv) / reference <= 0.01
