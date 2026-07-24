"""Validation messages designed for both UI display and automated checks."""

from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):
    ERROR = "Error"
    WARNING = "Warning"
    INFO = "Information"


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One actionable engineering or data-quality finding."""

    code: str
    severity: Severity
    message: str
    equipment_id: str = ""
    suggestion: str = ""

