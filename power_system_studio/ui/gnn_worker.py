"""Qt worker that keeps the GNN surrogate experiment off the GUI thread."""

from __future__ import annotations

import logging
import traceback

from PySide6.QtCore import QObject, Signal, Slot

from power_system_studio.domain.project import NetworkProject
from power_system_studio.studies.graph_learning import (
    GNNCancelled,
    GNNConfig,
    train_gnn_surrogate,
)


class GNNTrainWorker(QObject):
    """Own a project snapshot and emit only plain structured progress/results."""

    progress = Signal(int, str)
    loss_point = Signal(int, float, float)
    result_ready = Signal(object)
    cancelled = Signal()
    failed = Signal(str)
    finished = Signal()

    # Data generation is roughly half the wall time for typical settings.
    DATA_SHARE = 45

    def __init__(self, project: NetworkProject, config: GNNConfig):
        super().__init__()
        self.project = project
        self.config = config
        self._cancel_requested = False

    @Slot()
    def run(self) -> None:
        try:
            report = train_gnn_surrogate(
                self.project,
                self.config,
                data_progress=self._data_progress,
                epoch_progress=self._epoch_progress,
                cancelled=lambda: self._cancel_requested,
            )
            self.result_ready.emit(report)
        except GNNCancelled:
            self.cancelled.emit()
        except Exception:
            logging.getLogger(__name__).exception(
                "Unhandled background GNN experiment failure"
            )
            self.failed.emit(traceback.format_exc())
        finally:
            self.finished.emit()

    def _data_progress(self, solved: int, total: int) -> None:
        percent = int(self.DATA_SHARE * solved / max(total, 1))
        self.progress.emit(
            percent,
            f"Solving physics scenario {solved}/{total} with Newton-Raphson…",
        )

    def _epoch_progress(
        self, epoch: int, train_loss: float, validation_loss: float
    ) -> None:
        share = 100 - self.DATA_SHARE
        percent = self.DATA_SHARE + int(
            share * epoch / max(self.config.epochs, 1)
        )
        self.progress.emit(
            min(percent, 100),
            f"Epoch {epoch}/{self.config.epochs}  train {train_loss:.5f}  "
            f"validation {validation_loss:.5f}",
        )
        self.loss_point.emit(epoch, train_loss, validation_loss)

    def cancel(self) -> None:
        """Set a small thread-safe cancellation flag checked every step."""

        self._cancel_requested = True
