"""Branch terminal powers, loadings, and losses after a solved load flow."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from power_system_studio.domain.results import BranchResult
from power_system_studio.studies.common.network_model import NetworkCase


def calculate_branch_results(
    case: NetworkCase,
    voltage_magnitude: NDArray[np.float64],
    voltage_angle_rad: NDArray[np.float64],
) -> list[BranchResult]:
    """Calculate Sij = Vi * conj(yff*Vi + yft*Vj) at each branch end."""

    voltage = voltage_magnitude * np.exp(1j * voltage_angle_rad)
    base = case.project.system_base_mva
    results: list[BranchResult] = []
    for stamp in case.branch_stamps:
        i, j = stamp.from_index, stamp.to_index
        current_from = stamp.yff * voltage[i] + stamp.yft * voltage[j]
        current_to = stamp.ytf * voltage[i] + stamp.ytt * voltage[j]
        power_from = voltage[i] * np.conj(current_from) * base
        power_to = voltage[j] * np.conj(current_to) * base
        loss = power_from + power_to
        rating = stamp.branch.mva_rating
        loading = max(abs(power_from), abs(power_to)) / rating * 100.0 if rating > 0 else float("inf")
        results.append(
            BranchResult(
                branch_id=stamp.branch.id,
                branch_name=stamp.branch.name,
                from_bus=case.bus_names[i],
                to_bus=case.bus_names[j],
                from_p_mw=float(power_from.real),
                from_q_mvar=float(power_from.imag),
                to_p_mw=float(power_to.real),
                to_q_mvar=float(power_to.imag),
                loss_p_mw=float(loss.real),
                loss_q_mvar=float(loss.imag),
                loading_percent=float(loading),
                overloaded=loading > 100.0,
            )
        )
    return results

