import numpy as np
import pytest

from power_system_studio.studies.common.network_model import build_network_case


def test_two_bus_ybus_has_expected_stamp(two_bus_project) -> None:
    case = build_network_case(two_bus_project)
    series = 1 / complex(0.02, 0.2)
    expected = np.array([[series, -series], [-series, series]])
    assert case.ybus == pytest.approx(expected)
    assert np.allclose(case.ybus.sum(axis=1), 0.0)

