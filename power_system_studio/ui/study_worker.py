"""Qt worker that keeps numerical studies off the GUI thread."""

from __future__ import annotations

import logging
import traceback

from PySide6.QtCore import QObject, Signal, Slot

from power_system_studio.domain.enums import PowerFlowMethod
from power_system_studio.domain.project import NetworkProject
from power_system_studio.services.study_service import StudyService


class LoadFlowWorker(QObject):
    """Own a calculation snapshot and emit only plain structured results."""

    progress = Signal(int, float)
    result_ready = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        project: NetworkProject,
        method: PowerFlowMethod,
        tolerance: float,
        maximum_iterations: int,
    ):
        super().__init__()
        self.project = project
        self.method = method
        self.tolerance = tolerance
        self.maximum_iterations = maximum_iterations
        self._cancelled = False

    @Slot()
    def run(self) -> None:
        try:
            result = StudyService().run_power_flow(
                self.project,
                self.method,
                self.tolerance,
                self.maximum_iterations,
                lambda iteration, mismatch: self.progress.emit(iteration, mismatch),
                lambda: self._cancelled,
            )
            self.result_ready.emit(result)
        except Exception:
            logging.getLogger(__name__).exception("Unhandled background study failure")
            self.failed.emit(traceback.format_exc())
        finally:
            self.finished.emit()

    def cancel(self) -> None:
        """Set a small thread-safe cancellation flag checked every iteration."""

        self._cancelled = True
