"""Aggregate root for a saved power-system project."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable

from power_system_studio.app.configuration import MAX_BUSES
from power_system_studio.domain.equipment import (
    Bus,
    Equipment,
    ExternalGrid,
    Generator,
    Line,
    Load,
    Measurement,
    Shunt,
    Switch,
    Transformer,
    new_identifier,
)


@dataclass(slots=True)
class DiagramPosition:
    """Persisted canvas coordinates; deliberately independent of Qt."""

    x: float = 0.0
    y: float = 0.0


@dataclass(slots=True)
class NetworkProject:
    """Complete editable model and its diagram metadata."""

    id: str = field(default_factory=lambda: new_identifier("project"))
    name: str = "Untitled Project"
    description: str = ""
    system_base_mva: float = 100.0
    schema_version: int = 1
    created_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    modified_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    buses: list[Bus] = field(default_factory=list)
    external_grids: list[ExternalGrid] = field(default_factory=list)
    generators: list[Generator] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    transformers: list[Transformer] = field(default_factory=list)
    loads: list[Load] = field(default_factory=list)
    shunts: list[Shunt] = field(default_factory=list)
    switches: list[Switch] = field(default_factory=list)
    measurements: list[Measurement] = field(default_factory=list)
    diagram_positions: dict[str, DiagramPosition] = field(default_factory=dict)
    last_study_summary: dict[str, object] = field(default_factory=dict)

    def touch(self) -> None:
        """Update the modification timestamp after a user-visible edit."""

        self.modified_utc = datetime.now(timezone.utc).isoformat()

    def add_bus(self, bus: Bus) -> None:
        """Add a bus while enforcing the intentional educational limit."""

        if len(self.buses) >= MAX_BUSES:
            raise ValueError(
                f"This educational edition intentionally supports at most {MAX_BUSES} buses "
                "so its equations and iteration traces remain easy to inspect."
            )
        self.buses.append(bus)
        self.touch()

    def all_equipment(self) -> Iterable[Equipment]:
        """Iterate over every electrical object in stable display order."""

        groups = (
            self.buses,
            self.external_grids,
            self.generators,
            self.lines,
            self.transformers,
            self.loads,
            self.shunts,
            self.switches,
            self.measurements,
        )
        for group in groups:
            yield from group

    def equipment_by_id(self, equipment_id: str) -> Equipment | None:
        """Look up an equipment item without exposing list organization."""

        return next((item for item in self.all_equipment() if item.id == equipment_id), None)

    def bus_by_id(self, bus_id: str) -> Bus | None:
        """Look up a bus by its persistent identifier."""

        return next((bus for bus in self.buses if bus.id == bus_id), None)

    def active_branches(self) -> list[Line | Transformer]:
        """Return in-service branches not blocked by an open controlling switch."""

        blocked = {
            switch.controlled_equipment_id
            for switch in self.switches
            if switch.in_service and not switch.is_closed and switch.controlled_equipment_id
        }
        return [
            branch
            for branch in [*self.lines, *self.transformers]
            if branch.in_service and branch.id not in blocked
        ]

