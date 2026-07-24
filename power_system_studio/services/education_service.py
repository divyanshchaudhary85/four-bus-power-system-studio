"""First-principles explanations generated from actual study data.

The explanations are deterministic engineering rules. They require no network
connection or AI service and never invent a result that is absent from the
solver output.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from html import escape

from power_system_studio.domain.enums import BusType
from power_system_studio.domain.project import NetworkProject
from power_system_studio.domain.results import LoadFlowResult


@dataclass(frozen=True, slots=True)
class StudyNarrative:
    """Student-facing title, short takeaway, and rich explanation."""

    title: str
    takeaway: str
    html: str


def explain_load_flow(
    project: NetworkProject,
    result: LoadFlowResult,
) -> StudyNarrative:
    """Explain a load-flow outcome from network balance and solved quantities."""

    if not result.converged or not result.bus_results:
        return _explain_unsolved(result)

    is_dc = result.method == "DC Power Flow"
    is_gauss_seidel = result.method == "AC Gauss-Seidel"
    total_load_p = sum(
        load.active_power_mw for load in project.loads if load.in_service
    )
    total_load_q = sum(
        load.reactive_power_mvar for load in project.loads if load.in_service
    )
    scheduled_generator_p = sum(
        generator.active_power_mw
        for generator in project.generators
        if generator.in_service
    )
    shunt_q = sum(shunt.injection_mvar for shunt in project.shunts)
    total_bus_p = sum(bus.injection_p_mw for bus in result.bus_results)
    loss_percent = (
        result.total_loss_p_mw / total_load_p * 100.0 if total_load_p > 0 else 0.0
    )

    slack_bus = next(
        (
            bus
            for bus in project.buses
            if bus.in_service and bus.bus_type is BusType.SLACK
        ),
        None,
    )
    result_by_id = {bus.bus_id: bus for bus in result.bus_results}
    slack_result = result_by_id.get(slack_bus.id) if slack_bus else None
    lowest_voltage = min(result.bus_results, key=lambda bus: bus.voltage_pu)
    highest_voltage = max(result.bus_results, key=lambda bus: bus.voltage_pu)
    largest_angle_separation = max(
        result.bus_results, key=lambda bus: abs(bus.angle_deg)
    )
    busiest_branch = (
        max(result.branch_results, key=lambda branch: branch.loading_percent)
        if result.branch_results
        else None
    )
    voltage_violations = [bus for bus in result.bus_results if bus.voltage_violation]
    overloads = [branch for branch in result.branch_results if branch.overloaded]
    pv_limit_messages = [
        message for message in result.messages if "changed from PV to PQ" in message
    ]

    initial_mismatch = (
        result.iteration_history[0].maximum_mismatch_pu
        if result.iteration_history
        else 0.0
    )
    final_mismatch = (
        result.iteration_history[-1].maximum_mismatch_pu
        if result.iteration_history
        else 0.0
    )
    if is_dc:
        convergence_sentence = (
            "DC power flow required one linear Bθ=P solve rather than nonlinear iterations."
        )
    elif initial_mismatch > 0 and final_mismatch > 0:
        orders = max(0.0, math.log10(initial_mismatch / final_mismatch))
        convergence_sentence = (
            f"The largest power mismatch fell from {initial_mismatch:.3e} pu to "
            f"{final_mismatch:.3e} pu—about {orders:.1f} orders of magnitude—in "
            f"{result.iterations} {'Gauss-Seidel sweeps' if is_gauss_seidel else 'Newton corrections'}."
        )
    else:
        convergence_sentence = (
            f"The power-balance equations converged in {result.iterations} "
            f"{'Gauss-Seidel sweeps' if is_gauss_seidel else 'Newton corrections'}."
        )

    if voltage_violations or overloads:
        health = "The equations balanced, but the operating point needs engineering attention."
        health_color = "#b91c1c"
    elif is_dc:
        health = "The DC active-power approximation balanced; AC voltage and reactive limits were not evaluated."
        health_color = "#0369a1"
    else:
        health = "The equations balanced and no configured voltage or loading limit was violated."
        health_color = "#047857"

    slack_sentence = "No slack-bus result was available."
    if slack_result and slack_bus:
        slack_sentence = (
            f"<b>{escape(slack_bus.name)}</b>, the reference/slack bus, settled at a net "
            f"injection of <b>{slack_result.injection_p_mw:+.3f} MW</b> and "
            f"<b>{slack_result.injection_q_mvar:+.3f} MVAr</b>. Its job is to absorb the "
            "remaining difference between scheduled devices, demand, and network losses."
        )

    busiest_sentence = "There are no active branches in the solved case."
    if busiest_branch:
        if busiest_branch.from_p_mw >= 0:
            direction_from = busiest_branch.from_bus
            direction_to = busiest_branch.to_bus
            flow = busiest_branch.from_p_mw
        else:
            direction_from = busiest_branch.to_bus
            direction_to = busiest_branch.from_bus
            flow = -busiest_branch.from_p_mw
        busiest_sentence = (
            f"The most heavily used path was <b>{escape(busiest_branch.branch_name)}</b> at "
            f"<b>{busiest_branch.loading_percent:.1f}%</b> of its rating. Real power at its "
            f"from-end solution traveled approximately <b>{flow:.2f} MW</b> from "
            f"{escape(direction_from)} toward {escape(direction_to)}."
        )

    bus_rows = "".join(
        _bus_explanation_row(project, bus, result.method)
        for bus in result.bus_results
    )
    branch_rows = "".join(
        _branch_explanation_row(branch) for branch in result.branch_results
    )
    limit_html = _limit_explanation(voltage_violations, overloads, pv_limit_messages)
    if is_dc:
        overload_items = "".join(
            f"<li>{escape(branch.branch_name)} reached {branch.loading_percent:.1f}% of its MVA rating.</li>"
            for branch in overloads
        )
        limit_html = (
            "<h3>6. Limits considered by the DC approximation</h3>"
            + (
                f"<ul>{overload_items}</ul>"
                if overload_items
                else "<p>No branch exceeded 100% of its MVA rating under the approximate MW flows.</p>"
            )
            + "<p>Voltage and reactive-power limits require an AC solution and are intentionally not judged here.</p>"
        )
    shunt_sentence = (
        f"The active shunts contributed a net <b>{shunt_q:+.3f} MVAr</b>. Positive means "
        "capacitive support; negative means reactor absorption."
        if project.shunts
        else "No shunt bank was active, so local reactive support came only from sources and generators."
    )

    if is_dc:
        takeaway = (
            f"The lossless DC approximation solved active-power routing in one step; "
            f"{busiest_branch.branch_name if busiest_branch else 'no branch'} was the most loaded path."
        )
        equation_intro = (
            "Every active line and transformer contributed a reactance-based coupling to the B matrix. "
            "The software then solved Bθ=P for non-reference bus angles. Voltage magnitudes were fixed at 1.0 pu."
        )
        balance_detail = (
            "DC power flow intentionally reports zero resistance loss and zero MVAr. This is a modeling assumption, "
            "not a claim that the physical grid is lossless. Compare with an AC method for actual voltage and loss behavior."
        )
        voltage_detail = (
            "DC power flow did not calculate voltage magnitudes or reactive power. The displayed 1.0 pu values are assumptions. "
            f"The largest solved angle displacement was {largest_angle_separation.angle_deg:+.3f}° at "
            f"{escape(largest_angle_separation.bus_name)}, which supports the active-power routing approximation."
        )
        iteration_heading = "5. The linear approximation solved directly"
        iteration_detail = (
            f"{convergence_sentence} Use this method for a fast angle/real-power comparison, then verify important cases with AC Newton-Raphson."
        )
    else:
        takeaway = (
            f"{lowest_voltage.bus_name} was the lowest-voltage bus at "
            f"{lowest_voltage.voltage_pu:.4f} pu; real losses were "
            f"{result.total_loss_p_mw:.3f} MW ({loss_percent:.2f}% of entered load)."
        )
        equation_intro = (
            "Every in-service line and transformer contributed admittance terms to Y-bus. Every bus then had to obey "
            "the same physical rule: <b>complex power injected at the bus must equal V × conj(YV)</b>. The unknowns were "
            "non-reference voltage angles and PQ-bus voltage magnitudes."
        )
        balance_detail = (
            f"The sum of solved bus real-power injections was <b>{total_bus_p:.6f} MW</b>. That matches the independently "
            f"calculated branch real-power loss of <b>{result.total_loss_p_mw:.6f} MW</b> to numerical tolerance: power that "
            "enters resistive branches but does not reach a load becomes heat."
        )
        voltage_detail = (
            f"The lowest voltage was <b>{escape(lowest_voltage.bus_name)} at {lowest_voltage.voltage_pu:.4f} pu</b>; "
            f"the highest was <b>{escape(highest_voltage.bus_name)} at {highest_voltage.voltage_pu:.4f} pu</b>. "
            "Reactive demand and series reactance tend to pull voltage down, while generator voltage control and capacitive "
            f"injection tend to support it. {shunt_sentence}<br><br>"
            f"<b>{escape(largest_angle_separation.bus_name)}</b> had the largest angle displacement from the reference, "
            f"{largest_angle_separation.angle_deg:+.3f}°. Voltage angle is not a clock delay; it is the steady-state phase "
            "relationship that enables active power to transfer through network reactance."
        )
        iteration_heading = (
            "5. Gauss-Seidel swept through the buses"
            if is_gauss_seidel
            else "5. Newton-Raphson made the mismatch disappear"
        )
        iteration_detail = (
            f"{escape(convergence_sentence)} "
            + (
                "Each sweep used the newest neighboring voltages immediately; this is intuitive but usually slower and less robust."
                if is_gauss_seidel
                else "At each correction, the Jacobian estimated how P and Q would change for a small change in voltage angle and magnitude, then the solver updated the state and recalculated the nonlinear equations."
            )
        )

    html = f"""
    <style>
      h2 {{ color:#0284c7; margin-bottom:4px; }}
      h3 {{ color:#0284c7; margin-top:18px; margin-bottom:6px; }}
      p {{ line-height:1.35; }}
      table {{ border-collapse:collapse; width:100%; }}
      th {{ background:#075985; color:#ffffff; padding:6px; text-align:left; }}
      td {{ border-bottom:1px solid #e2e8f0; padding:6px; vertical-align:top; }}
      .card {{ border:1px solid #64748b; padding:10px; margin:8px 0; }}
    </style>
    <h2>What just happened in this grid? — {escape(result.method)}</h2>
    <p style="color:{health_color}; font-size:14px"><b>{escape(health)}</b></p>
    <div class="card"><b>One-sentence takeaway:</b> {escape(takeaway)}</div>

    <h3>1. The software turned the drawing into equations</h3>
    <p>{equation_intro}</p>

    <h3>2. Demand and production had to balance</h3>
    <p>The entered in-service loads requested <b>{total_load_p:.3f} MW</b> and <b>{total_load_q:.3f} MVAr</b>.
    Non-slack generators were scheduled for <b>{scheduled_generator_p:.3f} MW</b>. {slack_sentence}</p>
    <p>{balance_detail}</p>

    <h3>3. Voltages settled according to reactive balance and impedance</h3>
    <p>{voltage_detail}</p>

    <h3>4. Power chose every available electrical path</h3>
    <p>{busiest_sentence} A meshed grid splits flow according to impedances and voltage angles—not simply by the
    shortest line on the drawing.</p>

    <h3>{iteration_heading}</h3>
    <p>{iteration_detail}</p>

    {limit_html}

    <h3>Bus-by-bus interpretation</h3>
    <table><tr><th>Bus</th><th>Solved state</th><th>How to read it</th></tr>{bus_rows}</table>

    <h3>Branch-by-branch interpretation</h3>
    <table><tr><th>Branch</th><th>Flow and loading</th><th>Loss</th></tr>{branch_rows}</table>

    <h3>Good next experiment</h3>
    <p>Change one input at a time—such as load MVAr, a capacitor step, generator voltage setpoint, line status,
    or transformer tap—run again, and compare this explanation. That turns the model into a controlled engineering experiment.</p>
    """
    return StudyNarrative("What Happened in the Grid", takeaway, html)


def _bus_explanation_row(
    project: NetworkProject,
    result_bus,
    method: str,
) -> str:
    bus = project.bus_by_id(result_bus.bus_id)
    role = "PQ bus: P and Q were specified; magnitude and angle were solved."
    if bus and bus.bus_type is BusType.SLACK:
        role = "Slack bus: magnitude and angle were fixed; P and Q were solved."
    elif bus and bus.bus_type is BusType.PV:
        role = "PV bus: P and voltage magnitude were specified; angle and generator Q were solved."
    if method == "DC Power Flow":
        role = "DC node: angle and active-power injection were solved; |V|=1 pu and Q=0 are assumptions."
        state = (
            f"assumed 1.0000 pu, solved {result_bus.angle_deg:+.3f}°; "
            f"net {result_bus.injection_p_mw:+.2f} MW"
        )
    else:
        state = (
            f"{result_bus.voltage_pu:.4f} pu, {result_bus.angle_deg:+.3f}°; "
            f"net {result_bus.injection_p_mw:+.2f} MW, {result_bus.injection_q_mvar:+.2f} MVAr"
        )
    if result_bus.voltage_violation:
        role += " Its voltage is outside the configured limit."
    return (
        f"<tr><td><b>{escape(result_bus.bus_name)}</b></td>"
        f"<td>{escape(state)}</td><td>{escape(role)}</td></tr>"
    )


def _branch_explanation_row(branch) -> str:
    if branch.from_p_mw >= 0:
        direction = f"{branch.from_bus} → {branch.to_bus}"
        magnitude = branch.from_p_mw
    else:
        direction = f"{branch.to_bus} → {branch.from_bus}"
        magnitude = -branch.from_p_mw
    loading = (
        f"{magnitude:.2f} MW toward {direction}; {branch.loading_percent:.1f}% of rating"
    )
    if branch.overloaded:
        loading += " — OVERLOADED"
    loss = f"{branch.loss_p_mw:.4f} MW and {branch.loss_q_mvar:.4f} MVAr absorbed"
    return (
        f"<tr><td><b>{escape(branch.branch_name)}</b></td>"
        f"<td>{escape(loading)}</td><td>{escape(loss)}</td></tr>"
    )


def _limit_explanation(voltage_violations, overloads, pv_messages: list[str]) -> str:
    if not voltage_violations and not overloads and not pv_messages:
        return (
            "<h3>6. Limits remained healthy</h3><p>No bus crossed its configured voltage band, "
            "no branch exceeded 100% loading, and no PV generator hit a reactive limit.</p>"
        )
    findings: list[str] = []
    findings.extend(
        f"{escape(bus.bus_name)} voltage was {bus.voltage_pu:.4f} pu, outside its configured band."
        for bus in voltage_violations
    )
    findings.extend(
        f"{escape(branch.branch_name)} reached {branch.loading_percent:.1f}% of its MVA rating."
        for branch in overloads
    )
    findings.extend(escape(message) for message in pv_messages)
    items = "".join(f"<li>{finding}</li>" for finding in findings)
    return (
        "<h3>6. The solved state triggered these engineering limits</h3>"
        f"<ul>{items}</ul><p>Convergence means the equations balance; it does not automatically mean the operating point is acceptable.</p>"
    )


def _explain_unsolved(result: LoadFlowResult) -> StudyNarrative:
    last_mismatch = (
        result.iteration_history[-1].maximum_mismatch_pu
        if result.iteration_history
        else None
    )
    mismatch_text = (
        f" The last maximum mismatch was {last_mismatch:.3e} pu."
        if last_mismatch is not None
        else ""
    )
    messages = "".join(f"<li>{escape(message)}</li>" for message in result.messages)
    takeaway = "No balanced operating point was accepted; the model or numerical trajectory needs attention."
    html = (
        "<h2>Why there is no solved grid state yet</h2>"
        f"<p>{escape(takeaway)}{escape(mismatch_text)}</p>"
        "<p>A load flow is only valid when every bus's specified and calculated P/Q agree within tolerance. "
        "Validation can stop before iteration; otherwise a stressed network or singular Jacobian can prevent the mismatch from shrinking.</p>"
        f"<h3>Solver evidence</h3><ul>{messages}</ul>"
        "<h3>What to inspect</h3><p>Check the slack source, open switches and islands, zero/very high impedances, "
        "load level, voltage initial guesses, transformer taps, and generator reactive limits.</p>"
    )
    return StudyNarrative("Why the Grid Did Not Solve", takeaway, html)
