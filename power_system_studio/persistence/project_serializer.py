"""JSON serialization for :class:`NetworkProject`.

The decoder is explicit instead of relying on arbitrary class metadata. This
keeps saved project files readable and avoids executing data from a JSON file.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from enum import Enum
from pathlib import Path
from typing import Any, TypeVar

from power_system_studio.domain.enums import (
    BusType,
    ImpedanceUnit,
    MeasurementType,
    ShuntKind,
    SwitchKind,
)
from power_system_studio.domain.equipment import (
    Bus,
    ExternalGrid,
    Generator,
    Line,
    Load,
    Measurement,
    Shunt,
    Switch,
    Transformer,
)
from power_system_studio.domain.project import DiagramPosition, NetworkProject

T = TypeVar("T")


def _json_value(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    return value


class ProjectSerializer:
    """Read and write the stable, human-readable project schema."""

    CURRENT_SCHEMA_VERSION = 1

    @classmethod
    def to_dict(cls, project: NetworkProject) -> dict[str, Any]:
        """Convert a project to JSON-compatible primitive values."""

        data = _json_value(asdict(project))
        data["schema_version"] = cls.CURRENT_SCHEMA_VERSION
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NetworkProject:
        """Create a project from validated schema fields."""

        version = int(data.get("schema_version", 1))
        if version > cls.CURRENT_SCHEMA_VERSION:
            raise ValueError(
                f"Project schema {version} is newer than supported schema "
                f"{cls.CURRENT_SCHEMA_VERSION}. Please update the application."
            )

        simple_keys = {
            "id",
            "name",
            "description",
            "system_base_mva",
            "schema_version",
            "created_utc",
            "modified_utc",
            "last_study_summary",
        }
        project_values = {key: data[key] for key in simple_keys if key in data}
        project = NetworkProject(**project_values)
        project.buses = cls._items(data, "buses", Bus, {"bus_type": BusType})
        project.external_grids = cls._items(data, "external_grids", ExternalGrid)
        project.generators = cls._items(data, "generators", Generator)
        project.lines = cls._items(
            data, "lines", Line, {"impedance_unit": ImpedanceUnit}
        )
        project.transformers = cls._items(data, "transformers", Transformer)
        project.loads = cls._items(data, "loads", Load)
        project.shunts = cls._items(data, "shunts", Shunt, {"kind": ShuntKind})
        project.switches = cls._items(data, "switches", Switch, {"kind": SwitchKind})
        project.measurements = cls._items(
            data,
            "measurements",
            Measurement,
            {"measurement_type": MeasurementType},
        )
        project.diagram_positions = {
            key: DiagramPosition(**value)
            for key, value in data.get("diagram_positions", {}).items()
        }
        return project

    @staticmethod
    def _items(
        data: dict[str, Any],
        key: str,
        item_type: type[T],
        enum_fields: dict[str, type[Enum]] | None = None,
    ) -> list[T]:
        items: list[T] = []
        for raw in data.get(key, []):
            values = dict(raw)
            for field_name, enum_type in (enum_fields or {}).items():
                if field_name in values:
                    values[field_name] = enum_type(values[field_name])
            items.append(item_type(**values))
        return items

    @classmethod
    def save(cls, project: NetworkProject, path: str | Path) -> Path:
        """Atomically save a project so a failed write cannot corrupt the old file."""

        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".tmp")
        with temporary.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(cls.to_dict(project), stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        os.replace(temporary, target)
        return target

    @classmethod
    def load(cls, path: str | Path) -> NetworkProject:
        """Load a project file without mutating any existing application state."""

        with Path(path).open("r", encoding="utf-8") as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError("A project file must contain one JSON object at its root.")
        return cls.from_dict(data)

