"""Reusable benchmark models for numerical and persistence tests."""

import pytest

from power_system_studio.domain.enums import BusType
from power_system_studio.domain.equipment import Bus, ExternalGrid, Line, Load
from power_system_studio.domain.project import NetworkProject


@pytest.fixture
def two_bus_project() -> NetworkProject:
    project = NetworkProject(name="Two Bus Benchmark")
    source = Bus(id="b1", name="Source", bus_type=BusType.SLACK)
    load_bus = Bus(id="b2", name="Load", bus_type=BusType.PQ, minimum_voltage_pu=0.9)
    project.add_bus(source)
    project.add_bus(load_bus)
    project.external_grids.append(ExternalGrid(id="grid", connected_bus=source.id))
    project.lines.append(
        Line(
            id="line",
            name="Feeder",
            from_bus=source.id,
            to_bus=load_bus.id,
            resistance=0.02,
            reactance=0.2,
            mva_rating=100.0,
        )
    )
    project.loads.append(
        Load(id="load", connected_bus=load_bus.id, active_power_mw=50.0, reactive_power_mvar=20.0)
    )
    return project

