"""Deterministic student guidance for components and modeling gestures."""

from dataclasses import dataclass
from html import escape


@dataclass(frozen=True, slots=True)
class ComponentLesson:
    """Short contextual lesson displayed during selection and drag/drop."""

    title: str
    role: str
    grid_effect: str
    drop_instruction: str
    watch_for: str

    def palette_html(self) -> str:
        return (
            f"<h3 style='color:#0284c7; margin:0 0 6px 0'>{escape(self.title)}</h3>"
            f"<p style='margin:0 0 7px 0'><b>Why it exists:</b> {escape(self.role)}</p>"
            f"<p style='margin:0 0 7px 0'><b>Effect on the grid:</b> {escape(self.grid_effect)}</p>"
            f"<p style='margin:0'><b>Watch for:</b> {escape(self.watch_for)}</p>"
        )

    def drag_html(self) -> str:
        return (
            f"<b style='font-size:14px'>{escape(self.title)}</b><br>"
            f"{escape(self.role)}<br>"
            f"<span style='color:#0369a1'><b>Place it:</b> {escape(self.drop_instruction)}</span><br>"
            f"<span style='color:#475569'><b>Grid effect:</b> {escape(self.grid_effect)}</span>"
        )


COMPONENT_LESSONS: dict[str, ComponentLesson] = {
    "Bus": ComponentLesson(
        "Bus — the electrical meeting point",
        "A bus is a node where connected equipment shares one solved voltage magnitude and angle. It gives the equations a place to enforce power balance.",
        "Adding a bus creates another unknown electrical state. It does not supply or consume power by itself; attached sources, loads, shunts, and branches define what happens there.",
        "Drop on open canvas space. This edition intentionally stops at four buses so every equation remains inspectable.",
        "Choose the correct nominal kV and designate exactly one slack bus through an External Grid.",
    ),
    "ExternalGrid": ComponentLesson(
        "External Grid — the voltage and angle reference",
        "The external grid represents the much larger utility system beyond your model and anchors the slack-bus voltage and reference angle.",
        "It supplies or absorbs whatever real and reactive power remains after all scheduled generation, loads, shunts, and losses are balanced.",
        "Drop near the bus that should become the slack/reference bus.",
        "A load flow needs exactly one supported slack source; its calculated MW and MVAr are results, not fixed inputs.",
    ),
    "Generator": ComponentLesson(
        "Synchronous Generator — controlled power production",
        "A generator schedules active power and usually regulates its bus voltage by adjusting reactive power within capability limits.",
        "More MW changes power transfer and bus angles. Voltage control changes MVAr flow; if a Q limit is reached, the PV bus becomes PQ and voltage is no longer held exactly.",
        "Drop near the bus where the generator connects.",
        "Check active/reactive limits and the voltage setpoint. Unrealistic setpoints can cause high reactive output or convergence trouble.",
    ),
    "Line": ComponentLesson(
        "Transmission Line — the path for power transfer",
        "A line electrically couples two buses through resistance, reactance, and charging susceptance.",
        "Active and reactive power flow according to the terminal voltages and angle difference. Resistance creates MW loss; reactance influences voltage drop and MVAr flow.",
        "Ctrl-select exactly two buses, then drop the line anywhere on the canvas.",
        "Small impedance carries more power; a low MVA rating may overload. Never connect both ends to the same bus.",
    ),
    "Transformer": ComponentLesson(
        "Transformer — voltage-level and phase bridge",
        "A transformer connects buses across voltage levels while its leakage impedance limits current. Its tap and phase shift alter the voltage/angle relationship.",
        "Tap changes redistribute voltage and reactive power; phase shift changes active-power routing. Transformer impedance also creates losses and limits fault/current transfer.",
        "Ctrl-select the primary and secondary buses in order, then drop the transformer.",
        "Match winding kV values to the buses and keep the tap within its declared range.",
    ),
    "Load": ComponentLesson(
        "Load — electrical demand",
        "A load withdraws real power for useful work and reactive power for magnetic/electric fields. Phase 1 treats it as constant power.",
        "Increasing MW generally increases current, angle separation, and losses. Increasing MVAr demand usually depresses nearby voltage and raises reactive flow.",
        "Drop near the bus that serves the demand.",
        "Heavy constant-power demand can produce low voltage or a non-convergent stressed operating point.",
    ),
    "Capacitor": ComponentLesson(
        "Shunt Capacitor — local reactive support",
        "A capacitor supplies positive reactive power locally instead of making distant sources send all MVAr through the network.",
        "It often raises local voltage, reduces upstream reactive flow/current, and can reduce losses. Too much compensation may cause high voltage.",
        "Drop near the bus needing voltage or power-factor support.",
        "Switch bank steps gradually and compare voltage, MVAr flow, current, and loss before and after.",
    ),
    "Reactor": ComponentLesson(
        "Shunt Reactor — reactive absorption",
        "A reactor absorbs reactive power and is commonly used to restrain high voltage on lightly loaded or cable-rich systems.",
        "It tends to lower local voltage and increase reactive demand seen upstream. Excessive reactor MVAr can create undervoltage.",
        "Drop near the bus where reactive power should be absorbed.",
        "The UI accepts a positive nameplate magnitude; the model applies a negative reactive injection automatically.",
    ),
    "Breaker": ComponentLesson(
        "Circuit Breaker — operational topology control",
        "A breaker opens or closes an electrical path and is intended to interrupt load or fault current.",
        "Opening it removes the controlled branch from Y-bus and may reroute power, overload another path, or create an unsourced island.",
        "Select one line or transformer, then drop its breaker. Edit Is Closed to operate it.",
        "Always revalidate after switching. An isolated load bus cannot be solved without a source.",
    ),
    "Disconnect": ComponentLesson(
        "Disconnect Switch — visible isolation",
        "A disconnect provides an isolation point for maintenance; unlike a breaker, real equipment is not normally used to interrupt significant current.",
        "In this steady-state model, an open disconnect removes its controlled branch from topology just like an open breaker.",
        "Select one line or transformer, then drop the disconnect switch.",
        "Treat operating duty differently from a breaker even though the present topology effect is the same.",
    ),
}


def component_lesson(component_type: str) -> ComponentLesson:
    """Return help for a draggable component, including a safe fallback."""

    return COMPONENT_LESSONS.get(
        component_type,
        ComponentLesson(
            component_type,
            "This component contributes data to the electrical model.",
            "Its exact effect depends on its parameters and connections.",
            "Drop it on the intended location.",
            "Validate the model before running a study.",
        ),
    )
