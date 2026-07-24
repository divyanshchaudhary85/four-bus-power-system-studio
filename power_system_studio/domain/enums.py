"""Enumerations shared by model, persistence, UI, and studies."""

from enum import Enum


class BusType(str, Enum):
    SLACK = "Slack"
    PV = "PV"
    PQ = "PQ"


class ImpedanceUnit(str, Enum):
    PER_UNIT = "pu"
    OHM = "ohm"


class ShuntKind(str, Enum):
    CAPACITOR = "Capacitor"
    REACTOR = "Reactor"


class SwitchKind(str, Enum):
    BREAKER = "Circuit Breaker"
    DISCONNECT = "Disconnect Switch"


class MeasurementType(str, Enum):
    VOLTAGE_MAGNITUDE = "Voltage Magnitude"
    BUS_P_INJECTION = "Bus P Injection"
    BUS_Q_INJECTION = "Bus Q Injection"
    BRANCH_P_FLOW = "Branch P Flow"
    BRANCH_Q_FLOW = "Branch Q Flow"
    BRANCH_CURRENT = "Branch Current"


class StudyStatus(str, Enum):
    CONVERGED = "Converged"
    NOT_CONVERGED = "Not converged"
    CANCELLED = "Cancelled"
    INVALID = "Invalid model"


class PowerFlowMethod(str, Enum):
    """Implemented steady-state solution methods exposed in the study UI."""

    NEWTON_RAPHSON = "AC Newton-Raphson"
    GAUSS_SEIDEL = "AC Gauss-Seidel"
    DC_POWER_FLOW = "DC Power Flow"
