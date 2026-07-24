"""Power mismatch and analytical Newton-Raphson Jacobian equations."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


def calculate_power_injections(
    ybus: NDArray[np.complex128],
    voltage_magnitude: NDArray[np.float64],
    voltage_angle_rad: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Calculate bus P and Q injections from S = V * conj(YV)."""

    voltage = voltage_magnitude * np.exp(1j * voltage_angle_rad)
    injection = voltage * np.conj(ybus @ voltage)
    return injection.real, injection.imag


def build_jacobian(
    ybus: NDArray[np.complex128],
    voltage_magnitude: NDArray[np.float64],
    voltage_angle_rad: NDArray[np.float64],
    p_calculated: NDArray[np.float64],
    q_calculated: NDArray[np.float64],
    non_slack: list[int],
    pq: list[int],
) -> NDArray[np.float64]:
    """Assemble J = [[dP/dtheta, dP/dV], [dQ/dtheta, dQ/dV]]."""

    conductance = ybus.real
    susceptance = ybus.imag
    h = np.zeros((len(non_slack), len(non_slack)))
    n = np.zeros((len(non_slack), len(pq)))
    m = np.zeros((len(pq), len(non_slack)))
    l = np.zeros((len(pq), len(pq)))

    for row, i in enumerate(non_slack):
        for column, k in enumerate(non_slack):
            if i == k:
                h[row, column] = -q_calculated[i] - susceptance[i, i] * voltage_magnitude[i] ** 2
            else:
                angle = voltage_angle_rad[i] - voltage_angle_rad[k]
                h[row, column] = voltage_magnitude[i] * voltage_magnitude[k] * (
                    conductance[i, k] * np.sin(angle)
                    - susceptance[i, k] * np.cos(angle)
                )
        for column, k in enumerate(pq):
            if i == k:
                n[row, column] = p_calculated[i] / voltage_magnitude[i] + conductance[i, i] * voltage_magnitude[i]
            else:
                angle = voltage_angle_rad[i] - voltage_angle_rad[k]
                n[row, column] = voltage_magnitude[i] * (
                    conductance[i, k] * np.cos(angle)
                    + susceptance[i, k] * np.sin(angle)
                )

    for row, i in enumerate(pq):
        for column, k in enumerate(non_slack):
            if i == k:
                m[row, column] = p_calculated[i] - conductance[i, i] * voltage_magnitude[i] ** 2
            else:
                angle = voltage_angle_rad[i] - voltage_angle_rad[k]
                m[row, column] = -voltage_magnitude[i] * voltage_magnitude[k] * (
                    conductance[i, k] * np.cos(angle)
                    + susceptance[i, k] * np.sin(angle)
                )
        for column, k in enumerate(pq):
            if i == k:
                l[row, column] = q_calculated[i] / voltage_magnitude[i] - susceptance[i, i] * voltage_magnitude[i]
            else:
                angle = voltage_angle_rad[i] - voltage_angle_rad[k]
                l[row, column] = voltage_magnitude[i] * (
                    conductance[i, k] * np.sin(angle)
                    - susceptance[i, k] * np.cos(angle)
                )
    return np.block([[h, n], [m, l]])

