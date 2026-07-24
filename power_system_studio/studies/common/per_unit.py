"""Per-unit conversion formulas used by study builders."""

from __future__ import annotations

import math


def impedance_base_ohm(voltage_base_kv: float, power_base_mva: float) -> float:
    """Return three-phase impedance base: Zbase = kV_LL^2 / MVA_3ph."""

    if voltage_base_kv <= 0 or power_base_mva <= 0:
        raise ValueError("Voltage and power bases must be greater than zero.")
    return voltage_base_kv**2 / power_base_mva


def current_base_ampere(voltage_base_kv: float, power_base_mva: float) -> float:
    """Return line-current base: Ibase = MVA/(sqrt(3) kV)."""

    if voltage_base_kv <= 0 or power_base_mva <= 0:
        raise ValueError("Voltage and power bases must be greater than zero.")
    return power_base_mva * 1_000.0 / (math.sqrt(3.0) * voltage_base_kv)


def ohm_to_per_unit(impedance_ohm: float, voltage_base_kv: float, power_base_mva: float) -> float:
    """Convert an impedance in ohms to per unit on the supplied bases."""

    return impedance_ohm / impedance_base_ohm(voltage_base_kv, power_base_mva)


def change_impedance_base(
    impedance_pu: float,
    old_mva_base: float,
    new_mva_base: float,
    old_kv_base: float,
    new_kv_base: float,
) -> float:
    """Move a per-unit impedance between MVA/kV bases.

    Zpu,new = Zpu,old * (Snew/Sold) * (Vold/Vnew)^2.
    """

    if min(old_mva_base, new_mva_base, old_kv_base, new_kv_base) <= 0:
        raise ValueError("All bases must be greater than zero.")
    return impedance_pu * (new_mva_base / old_mva_base) * (old_kv_base / new_kv_base) ** 2


def split_impedance_magnitude(magnitude_pu: float, x_over_r: float) -> complex:
    """Split |Z| into R+jX using the equipment X/R ratio."""

    if magnitude_pu <= 0 or x_over_r <= 0:
        raise ValueError("Impedance magnitude and X/R ratio must be positive.")
    resistance = magnitude_pu / math.sqrt(1.0 + x_over_r**2)
    return complex(resistance, resistance * x_over_r)

