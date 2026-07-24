import numpy as np
import pytest

from power_system_studio.studies.common.network_model import build_network_case
from power_system_studio.studies.load_flow.equations import (
    build_jacobian,
    calculate_power_injections,
)


def test_flat_start_has_zero_injection_for_unshunted_line(two_bus_project) -> None:
    case = build_network_case(two_bus_project)
    p, q = calculate_power_injections(case.ybus, np.ones(2), np.zeros(2))
    assert p == pytest.approx([0.0, 0.0])
    assert q == pytest.approx([0.0, 0.0])


def test_analytical_jacobian_matches_finite_difference(two_bus_project) -> None:
    case = build_network_case(two_bus_project)
    vm = np.array([1.0, 0.98])
    va = np.array([0.0, -0.05])
    p, q = calculate_power_injections(case.ybus, vm, va)
    analytical = build_jacobian(case.ybus, vm, va, p, q, [1], [1])
    epsilon = 1e-7
    p_angle, q_angle = calculate_power_injections(case.ybus, vm, va + np.array([0.0, epsilon]))
    p_voltage, q_voltage = calculate_power_injections(case.ybus, vm + np.array([0.0, epsilon]), va)
    numerical = np.array(
        [
            [(p_angle[1] - p[1]) / epsilon, (p_voltage[1] - p[1]) / epsilon],
            [(q_angle[1] - q[1]) / epsilon, (q_voltage[1] - q[1]) / epsilon],
        ]
    )
    assert analytical == pytest.approx(numerical, rel=2e-6, abs=2e-6)

