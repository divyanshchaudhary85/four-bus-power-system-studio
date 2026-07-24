"""Connectivity and island detection for the calculation-ready network."""

from __future__ import annotations

from dataclasses import dataclass

from power_system_studio.domain.project import NetworkProject


@dataclass(frozen=True, slots=True)
class Island:
    bus_ids: tuple[str, ...]
    has_source: bool


class TopologyService:
    """Build bus adjacency after service status and open switches are applied."""

    @staticmethod
    def adjacency(project: NetworkProject) -> dict[str, set[str]]:
        active_buses = {bus.id for bus in project.buses if bus.in_service}
        graph = {bus_id: set() for bus_id in active_buses}
        for branch in project.active_branches():
            if branch.from_bus in graph and branch.to_bus in graph:
                graph[branch.from_bus].add(branch.to_bus)
                graph[branch.to_bus].add(branch.from_bus)
        return graph

    @classmethod
    def islands(cls, project: NetworkProject) -> list[Island]:
        graph = cls.adjacency(project)
        source_buses = {
            grid.connected_bus for grid in project.external_grids if grid.in_service
        } | {generator.connected_bus for generator in project.generators if generator.in_service}
        unseen = set(graph)
        islands: list[Island] = []
        while unseen:
            start = next(iter(unseen))
            stack = [start]
            component: set[str] = set()
            while stack:
                bus_id = stack.pop()
                if bus_id in component:
                    continue
                component.add(bus_id)
                stack.extend(graph[bus_id] - component)
            unseen -= component
            islands.append(
                Island(tuple(sorted(component)), bool(component & source_buses))
            )
        return islands

