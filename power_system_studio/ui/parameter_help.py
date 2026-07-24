"""Plain-language definitions for every editable power-system parameter."""

from __future__ import annotations


VOLTAGE_LEVELS_KV: tuple[float, ...] = (
    0.208,
    0.4,
    0.48,
    2.4,
    4.16,
    6.6,
    11.0,
    12.47,
    13.8,
    22.0,
    33.0,
    34.5,
    66.0,
    69.0,
    110.0,
    115.0,
    132.0,
    138.0,
    220.0,
    230.0,
    345.0,
    400.0,
    500.0,
    765.0,
)


GENERAL_DEFINITIONS: dict[str, str] = {
    "id": "A permanent internal identifier. Connections use this value so renaming equipment does not break the model.",
    "name": "The human-readable label shown on the diagram, tables, logs, and reports.",
    "in_service": "Whether the equipment participates in the study. False means it is intentionally removed from the active model.",
    "connected_bus": "The electrical node where this one-terminal device is attached and shares the bus voltage.",
    "from_bus": "The reference end of a branch. Reported from-end flow is positive when power enters the branch here.",
    "to_bus": "The opposite terminal of a branch. It must reference a different, in-service bus.",
    "nominal_kv": "The rated line-to-line voltage level in kilovolts. It establishes the voltage base for physical-unit conversion.",
    "bus_type": "Slack fixes voltage and angle; PV fixes generator MW and voltage magnitude; PQ fixes net MW and MVAr.",
    "initial_voltage_pu": "The starting voltage magnitude supplied to an iterative AC solver. 1.0 pu means 100% of nominal voltage.",
    "initial_angle_deg": "The starting voltage phase angle in electrical degrees. The slack bus provides the angle reference.",
    "minimum_voltage_pu": "The lowest acceptable operating voltage. A solved value below it is flagged as undervoltage.",
    "maximum_voltage_pu": "The highest acceptable operating voltage. A solved value above it is flagged as overvoltage.",
    "base_mva": "The bus/equipment power base used to express quantities in per unit. Project calculations use the system MVA base.",
    "voltage_pu": "The external-grid voltage magnitude as a fraction of nominal voltage; 1.02 means 102% of nominal.",
    "angle_deg": "The external-grid phase-angle reference in electrical degrees, normally set to zero.",
    "short_circuit_mva": "A simple measure of source strength. Higher fault MVA means a stiffer grid with lower equivalent impedance.",
    "x_over_r": "Reactance divided by resistance. It determines how a nameplate impedance magnitude is split into R and X.",
    "minimum_p_mw": "The minimum permitted real-power output or exchange in megawatts.",
    "maximum_p_mw": "The maximum permitted real-power output or exchange in megawatts.",
    "minimum_q_mvar": "The most reactive power the source can absorb; negative values usually represent absorption.",
    "maximum_q_mvar": "The most reactive power the source can inject while attempting to support voltage.",
    "active_power_mw": "Real power in megawatts—the part that transfers net energy and performs useful work.",
    "voltage_setpoint_pu": "The voltage magnitude a PV generator tries to maintain by changing reactive output within its Q limits.",
    "positive_sequence_r_pu": "Generator positive-sequence resistance in per unit, reserved for source and short-circuit modeling.",
    "positive_sequence_x_pu": "Generator positive-sequence reactance in per unit, reserved for source and short-circuit modeling.",
    "resistance": "Line series resistance. It causes real-power loss and heating; its unit is selected separately.",
    "reactance": "Line series reactance. It strongly influences power transfer, voltage drop, and reactive flow.",
    "charging_susceptance": "Total line shunt charging. It represents electric-field reactive injection, split equally between both ends.",
    "impedance_unit": "Whether line R/X are entered directly in per unit or in physical ohms for automatic conversion.",
    "mva_rating": "The branch or transformer apparent-power capability. Loading above 100% is flagged as an overload.",
    "length_km": "Physical line length in kilometres, stored for engineering context and future parameter calculators.",
    "primary_kv": "The rated line-to-line voltage of the transformer's from/primary winding.",
    "secondary_kv": "The rated line-to-line voltage of the transformer's to/secondary winding.",
    "impedance_percent": "Transformer leakage impedance on its own rating. It limits transfer/fault current and causes voltage drop.",
    "tap_ratio": "Off-nominal turns ratio on the from side. Changing it shifts the downstream voltage and reactive-power pattern.",
    "phase_shift_deg": "Transformer phase displacement in degrees. It can deliberately redirect active power in a meshed grid.",
    "minimum_tap": "Lowest mechanically/electrically allowed tap ratio.",
    "maximum_tap": "Highest mechanically/electrically allowed tap ratio.",
    "tap_step": "Discrete change in ratio for one tap position; automatic tap control is not yet enabled.",
    "reactive_power_mvar": "Reactive power in MVAr—the oscillating field energy that strongly affects voltage and current.",
    "load_model": "How demand changes with voltage. The current solver implements Constant Power; ZIP fields preserve future options.",
    "constant_power_percent": "Share of a ZIP load that attempts to draw the same MW/MVAr even when voltage changes.",
    "constant_current_percent": "Share of a future ZIP load whose current remains approximately constant as voltage changes.",
    "constant_impedance_percent": "Share of a future ZIP load behaving like fixed impedance, so power changes roughly with voltage squared.",
    "kind": "The equipment subtype, such as capacitor/reactor or breaker/disconnect, which determines its sign or operating role.",
    "number_of_steps": "Total independently switchable sections in a shunt bank.",
    "active_steps": "How many shunt sections are currently connected. Zero means the bank contributes no MVAr.",
    "switched": "Whether the shunt is intended for stepped switching rather than permanently fixed operation.",
    "is_closed": "Closed keeps the controlled branch electrically connected; open removes that branch from topology and Y-bus.",
    "normal_closed": "The switch's usual planning state, useful for identifying an abnormal present configuration.",
    "controlled_equipment_id": "The line or transformer whose electrical path is opened or closed by this switch.",
    "current_rating_a": "Optional continuous current capability in amperes. It is stored for monitoring extensions.",
    "measurement_type": "The physical quantity observed: bus voltage/injection or branch power/current.",
    "value": "The measured numerical reading in the unit implied by its measurement type.",
    "standard_deviation": "Expected one-sigma measurement uncertainty. Smaller values give a measurement more estimator weight.",
    "connected_branch": "The line or transformer observed by a branch measurement.",
    "from_end": "True measures the branch from terminal; false measures the opposite terminal, where signs can differ.",
    "rejected": "Marks a measurement excluded by the user or future bad-data detection.",
    "system_base_mva": "The common three-phase MVA base used to convert all network powers and impedances into per unit.",
    "schema_version": "Saved-file format version used to migrate older projects safely.",
}


CONTEXT_DEFINITIONS: dict[tuple[str, str], str] = {
    ("Load", "reactive_power_mvar"): "Reactive demand consumed by the load. More positive MVAr usually increases current and depresses nearby voltage.",
    ("Shunt", "reactive_power_mvar"): "Positive nameplate MVAr magnitude for the full bank. Capacitors inject it; reactors apply it as negative injection.",
    ("Shunt", "nominal_kv"): "Voltage for which the shunt bank is rated. It should match its connected bus voltage level.",
    ("Generator", "active_power_mw"): "Scheduled real-power production. It is fixed at a PV bus unless the generator is out of service.",
    ("Load", "active_power_mw"): "Real-power demand consumed by the load for useful energy conversion.",
    ("Transformer", "x_over_r"): "Transformer leakage X/R ratio used to split percent impedance into resistance and reactance.",
    ("ExternalGrid", "minimum_p_mw"): "Minimum allowed net real-power exchange with the larger utility system.",
    ("ExternalGrid", "maximum_p_mw"): "Maximum allowed net real-power exchange with the larger utility system.",
}


def parameter_definition(equipment, field_name: str) -> str:
    """Return a complete layman definition for an equipment field."""

    contextual = CONTEXT_DEFINITIONS.get((type(equipment).__name__, field_name))
    if contextual:
        return contextual
    return GENERAL_DEFINITIONS.get(
        field_name,
        "This value is stored with the component and validated before its relevant engineering study.",
    )

