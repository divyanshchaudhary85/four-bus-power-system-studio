import math

import pytest

from power_system_studio.studies.common.per_unit import (
    change_impedance_base,
    current_base_ampere,
    impedance_base_ohm,
    ohm_to_per_unit,
)


def test_per_unit_base_formulas() -> None:
    assert impedance_base_ohm(230.0, 100.0) == pytest.approx(529.0)
    assert current_base_ampere(230.0, 100.0) == pytest.approx(251.021856)
    assert ohm_to_per_unit(52.9, 230.0, 100.0) == pytest.approx(0.1)


def test_impedance_base_change() -> None:
    expected = 0.1 * (200.0 / 100.0) * (230.0 / 115.0) ** 2
    assert change_impedance_base(0.1, 100.0, 200.0, 230.0, 115.0) == pytest.approx(expected)


def test_invalid_base_is_rejected() -> None:
    with pytest.raises(ValueError, match="greater than zero"):
        impedance_base_ohm(0.0, 100.0)

