"""Educational conversion of a power network into graph-learning features.

This module does not pretend that a trained neural network is present.  It
shows, deterministically, how the same project could be represented for a
graph neural network: buses become nodes, branches become edges, measurements
become observed features, and a solved power flow supplies supervised labels.
"""

from __future__ import annotations

from html import escape

from power_system_studio.domain.equipment import Line
from power_system_studio.domain.project import NetworkProject
from power_system_studio.domain.results import LoadFlowResult


def graph_learning_explanation(
    project: NetworkProject,
    result: LoadFlowResult | None = None,
) -> str:
    """Return an HTML explanation and feature preview for the current project."""

    bus_results = {
        item.bus_id: item for item in (result.bus_results if result else [])
    }
    branch_results = {
        item.branch_id: item for item in (result.branch_results if result else [])
    }
    measurement_count_by_bus = {bus.id: 0 for bus in project.buses}
    measurement_count_by_branch = {
        branch.id: 0 for branch in [*project.lines, *project.transformers]
    }
    for measurement in project.measurements:
        if not measurement.in_service:
            continue
        if measurement.connected_bus in measurement_count_by_bus:
            measurement_count_by_bus[measurement.connected_bus] += 1
        if measurement.connected_branch in measurement_count_by_branch:
            measurement_count_by_branch[measurement.connected_branch] += 1

    node_rows: list[str] = []
    for bus in project.buses:
        load_p = sum(
            load.active_power_mw
            for load in project.loads
            if load.in_service and load.connected_bus == bus.id
        )
        load_q = sum(
            load.reactive_power_mvar
            for load in project.loads
            if load.in_service and load.connected_bus == bus.id
        )
        generation_p = sum(
            generator.active_power_mw
            for generator in project.generators
            if generator.in_service and generator.connected_bus == bus.id
        )
        solved = bus_results.get(bus.id)
        label = (
            f"|V|={solved.voltage_pu:.4f} pu, angle={solved.angle_deg:+.3f}&deg;"
            if solved
            else "Run power flow to create a physics label"
        )
        node_rows.append(
            "<tr>"
            f"<td><b>{escape(bus.name)}</b></td>"
            f"<td>{bus.nominal_kv:g} kV; {escape(bus.bus_type.value)}</td>"
            f"<td>load=({load_p:.1f} MW, {load_q:.1f} MVAr); generation={generation_p:.1f} MW; "
            f"measurements={measurement_count_by_bus[bus.id]}</td>"
            f"<td>{label}</td>"
            "</tr>"
        )

    edge_rows: list[str] = []
    for branch in [*project.lines, *project.transformers]:
        from_bus = project.bus_by_id(branch.from_bus)
        to_bus = project.bus_by_id(branch.to_bus)
        if isinstance(branch, Line):
            features = (
                f"line; R={branch.resistance:g}, X={branch.reactance:g}, "
                f"B={branch.charging_susceptance:g}; rating={branch.mva_rating:g} MVA"
            )
        else:
            features = (
                f"transformer; Z={branch.impedance_percent:g}%, tap={branch.tap_ratio:g}, "
                f"phase={branch.phase_shift_deg:g}&deg;; rating={branch.mva_rating:g} MVA"
            )
        solved = branch_results.get(branch.id)
        label = (
            f"P={solved.from_p_mw:+.2f} MW; loading={solved.loading_percent:.1f}%"
            if solved
            else "Run power flow to create a physics label"
        )
        edge_rows.append(
            "<tr>"
            f"<td><b>{escape(branch.name)}</b></td>"
            f"<td>{escape(from_bus.name if from_bus else branch.from_bus)} &harr; "
            f"{escape(to_bus.name if to_bus else branch.to_bus)}</td>"
            f"<td>{features}; measurements={measurement_count_by_branch[branch.id]}</td>"
            f"<td>{label}</td>"
            "</tr>"
        )

    result_note = (
        f"The current <b>{escape(result.method)}</b> result supplies target labels. "
        "A learning experiment could train on many varied solved scenarios and then compare predictions with held-out physics solutions."
        if result and result.converged
        else "Run a power flow first. Its solved voltages, angles, and branch flows will appear as physics-generated labels."
    )
    nodes = "".join(node_rows) or "<tr><td colspan='4'>Add buses to create graph nodes.</td></tr>"
    edges = "".join(edge_rows) or "<tr><td colspan='4'>Add lines or transformers to create graph edges.</td></tr>"
    return f"""
    <style>
      h2, h3 {{ color:#0284c7; }}
      table {{ border-collapse:collapse; width:100%; }}
      th {{ background:#075985; color:white; padding:6px; text-align:left; }}
      td {{ border-bottom:1px solid #64748b; padding:6px; vertical-align:top; }}
      .notice {{ border:1px solid #38bdf8; padding:10px; margin:8px 0; }}
    </style>
    <h2>Grid as a graph-learning problem</h2>
    <div class="notice"><b>Important:</b> This is an original educational graph representation inspired by
    publicly described topology-aware grid modeling. It contains no Pravah proprietary code, data, or trained model.
    The trusted calculation in this application remains the engineering power-flow solver.</div>
    <p>A graph neural network sees a grid in much the same structural way as the one-line diagram:
    <b>buses are nodes</b>, <b>lines and transformers are edges</b>, and equipment or measurements become numbers
    attached to those nodes and edges. During message passing, each bus gathers information from neighboring buses
    through the connecting branch. Repeating that step lets a local change influence farther parts of the network.</p>
    <p>{result_note} These are physics-generated labels, not hand-written answers.</p>
    <h3>Node feature preview</h3>
    <table><tr><th>Node / bus</th><th>Identity features</th><th>Input features</th><th>Physics label</th></tr>{nodes}</table>
    <h3>Edge feature preview</h3>
    <table><tr><th>Edge / branch</th><th>Connection</th><th>Input features</th><th>Physics label</th></tr>{edges}</table>
    <h3>A safe student experiment</h3>
    <p>Generate many copies of this four-bus case with varied load, generation, shunt steps, and outages; solve each
    copy with Newton-Raphson; use the input columns as features and the physics-label columns as targets. Split by
    scenario before training, retain physical units and topology, and always check learned predictions against the
    solver and engineering limits. A prediction is not a replacement for model validation.</p>
    """
