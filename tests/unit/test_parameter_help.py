from dataclasses import fields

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
from power_system_studio.ui.parameter_help import (
    VOLTAGE_LEVELS_KV,
    parameter_definition,
)


def test_every_equipment_parameter_has_a_specific_plain_language_definition() -> None:
    fallback = "This value is stored with the component"
    for equipment in (
        Bus(),
        ExternalGrid(),
        Generator(),
        Line(),
        Transformer(),
        Load(),
        Shunt(),
        Switch(),
        Measurement(),
    ):
        for model_field in fields(equipment):
            definition = parameter_definition(equipment, model_field.name)
            assert len(definition) >= 30
            assert fallback not in definition, (
                type(equipment).__name__,
                model_field.name,
            )


def test_voltage_presets_span_low_voltage_through_extra_high_voltage() -> None:
    assert min(VOLTAGE_LEVELS_KV) <= 0.208
    assert 11.0 in VOLTAGE_LEVELS_KV
    assert 33.0 in VOLTAGE_LEVELS_KV
    assert 230.0 in VOLTAGE_LEVELS_KV
    assert max(VOLTAGE_LEVELS_KV) >= 765.0

