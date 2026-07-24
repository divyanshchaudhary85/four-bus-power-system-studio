"""GNN Lab: train an inspectable graph-network surrogate on the open model.

The panel never replaces the physics solvers. It generates many perturbed
copies of the user's network, labels each one with the real Newton-Raphson
solution, trains a small NumPy message-passing network, and then shows,
honestly, how close the learned surrogate gets on held-out scenarios.
"""

from __future__ import annotations

from collections.abc import Callable
from html import escape

import numpy as np
from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from power_system_studio.domain.project import NetworkProject
from power_system_studio.services.project_service import ProjectService
from power_system_studio.studies.graph_learning import GNNConfig, GNNTrainingReport
from power_system_studio.ui.gnn_worker import GNNTrainWorker

TRAIN_COLOR = QColor("#0ea5e9")
TEST_COLOR = QColor("#a78bfa")


class LossCurveWidget(QWidget):
    """Paint the training and held-out loss history on a log scale."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.points: list[tuple[int, float, float]] = []
        self.setMinimumHeight(180)

    def reset(self) -> None:
        self.points = []
        self.update()

    def add_point(self, epoch: int, train_loss: float, test_loss: float) -> None:
        self.points.append((epoch, train_loss, test_loss))
        self.update()

    def set_history(self, history: list[tuple[int, float, float]]) -> None:
        self.points = list(history)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(8, 8, -8, -8)
        text_color = self.palette().windowText().color()
        muted = QColor(text_color)
        muted.setAlpha(120)
        if len(self.points) < 2:
            painter.setPen(muted)
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter,
                "Loss curves appear here while the network trains.",
            )
            painter.end()
            return
        epochs = [item[0] for item in self.points]
        losses = [
            np.log10(max(value, 1e-12))
            for item in self.points
            for value in (item[1], item[2])
        ]
        low, high = min(losses), max(losses)
        if high - low < 1e-9:
            high = low + 1.0
        plot = rect.adjusted(6, 14, -6, -20)

        grid_pen = QPen(muted)
        grid_pen.setWidthF(0.6)
        painter.setPen(grid_pen)
        for step in range(5):
            y = plot.top() + plot.height() * step / 4
            painter.drawLine(plot.left(), int(y), plot.right(), int(y))

        def position(epoch: int, loss: float) -> tuple[float, float]:
            x = plot.left() + plot.width() * (epoch - epochs[0]) / max(
                epochs[-1] - epochs[0], 1
            )
            fraction = (np.log10(max(loss, 1e-12)) - low) / (high - low)
            return x, plot.bottom() - plot.height() * fraction

        for column, color in ((1, TRAIN_COLOR), (2, TEST_COLOR)):
            pen = QPen(color)
            pen.setWidthF(2.2)
            painter.setPen(pen)
            previous = None
            for item in self.points:
                current = position(item[0], item[column])
                if previous is not None:
                    painter.drawLine(
                        int(previous[0]), int(previous[1]),
                        int(current[0]), int(current[1]),
                    )
                previous = current

        painter.setPen(text_color)
        painter.drawText(
            rect.left() + 4, rect.top() + 10,
            f"log10 loss  {low:.1f} … {high:.1f}",
        )
        legend_y = rect.bottom() - 4
        painter.setPen(QPen(TRAIN_COLOR, 6))
        painter.drawPoint(rect.left() + 8, legend_y - 4)
        painter.setPen(text_color)
        painter.drawText(rect.left() + 16, legend_y, "training loss")
        painter.setPen(QPen(TEST_COLOR, 6))
        painter.drawPoint(rect.left() + 110, legend_y - 4)
        painter.setPen(text_color)
        painter.drawText(rect.left() + 118, legend_y, "held-out loss")
        painter.end()


class GNNLabPanel(QWidget):
    """Self-contained experiment tab wired to a background training worker."""

    busy_changed = Signal(bool)

    def __init__(
        self,
        project_supplier: Callable[[], NetworkProject],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._project_supplier = project_supplier
        self._worker_thread: QThread | None = None
        self._worker: GNNTrainWorker | None = None
        self._report: GNNTrainingReport | None = None
        self._run_invalidated = False
        self._external_study_busy = False
        self._build_ui()

    # ------------------------------------------------------------------ UI --
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.scenarios_input = self._spin(30, 400, 120, "Scenarios")
        self.hidden_input = self._spin(4, 64, 16, "Hidden units")
        self.layers_input = self._spin(1, 4, 2, "Message-passing layers")
        self.epochs_input = self._spin(100, 3000, 600, "Epochs")
        self.rate_input = QComboBox()
        for value in ("0.003", "0.01", "0.03"):
            self.rate_input.addItem(value)
        self.rate_input.setCurrentText("0.01")
        self.rate_input.setToolTip(
            "Adam learning rate. Larger trains faster but can overshoot."
        )
        for label, widget in (
            ("Scenarios", self.scenarios_input),
            ("Hidden", self.hidden_input),
            ("Layers", self.layers_input),
            ("Epochs", self.epochs_input),
            ("Learn rate", self.rate_input),
        ):
            controls.addWidget(QLabel(label))
            controls.addWidget(widget)
        self.train_button = QPushButton("Train GNN Surrogate")
        self.train_button.setObjectName("gnnTrainButton")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        controls.addWidget(self.train_button)
        controls.addWidget(self.cancel_button)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("Ready")
        controls.addWidget(self.progress_bar, 1)
        layout.addLayout(controls)

        self.status_label = QLabel(
            "Every label is produced live by the Newton-Raphson solver on a "
            "perturbed copy of your network. Nothing here is pre-computed."
        )
        self.status_label.setObjectName("hintText")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        curve_card = QFrame()
        curve_card.setObjectName("gnnCard")
        curve_layout = QVBoxLayout(curve_card)
        curve_title = QLabel("Learning curve")
        curve_title.setObjectName("cardTitle")
        curve_layout.addWidget(curve_title)
        self.loss_curve = LossCurveWidget()
        curve_layout.addWidget(self.loss_curve, 1)
        splitter.addWidget(curve_card)

        detail_tabs = QTabWidget()
        predictions_page = QWidget()
        predictions_layout = QVBoxLayout(predictions_page)
        metrics = QHBoxLayout()
        self.metric_v = self._metric_card("Untouched test |V| MAE", "—")
        self.metric_angle = self._metric_card("Untouched test angle MAE", "—")
        self.metric_data = self._metric_card("Converged physics scenarios", "—")
        for card in (self.metric_v, self.metric_angle, self.metric_data):
            metrics.addWidget(card)
        predictions_layout.addLayout(metrics)
        self.prediction_table = QTableWidget(0, 8)
        self.prediction_table.setHorizontalHeaderLabels(
            [
                "Case",
                "Bus",
                "NR |V| (pu)",
                "GNN |V| (pu)",
                "|V| error (pu)",
                "NR angle (°)",
                "GNN angle (°)",
                "Angle error (°)",
            ]
        )
        self.prediction_table.setAlternatingRowColors(True)
        self.prediction_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.prediction_table.horizontalHeader().setStretchLastSection(True)
        predictions_layout.addWidget(self.prediction_table, 1)
        detail_tabs.addTab(predictions_page, "Predictions vs Physics")

        self.explanation_view = QTextBrowser()
        self.explanation_view.setHtml(self._intro_html())
        detail_tabs.addTab(self.explanation_view, "How It Works")
        splitter.addWidget(detail_tabs)
        splitter.setSizes([420, 700])
        layout.addWidget(splitter, 1)

        self.train_button.clicked.connect(self.start_training)
        self.cancel_button.clicked.connect(self.cancel_training)

    @staticmethod
    def _spin(minimum: int, maximum: int, value: int, hint: str) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        spin.setToolTip(hint)
        return spin

    @staticmethod
    def _metric_card(title: str, value: str) -> QFrame:
        card = QFrame()
        card.setObjectName("gnnCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 8, 12, 8)
        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")
        value_label = QLabel(value)
        value_label.setObjectName("metricValue")
        card_layout.addWidget(title_label)
        card_layout.addWidget(value_label)
        card.value_label = value_label  # type: ignore[attr-defined]
        return card

    # ------------------------------------------------------------ lifecycle --
    def is_busy(self) -> bool:
        return self._worker_thread is not None

    def set_external_study_busy(self, busy: bool) -> None:
        """Prevent two CPU-bound numerical studies from running together."""

        self._external_study_busy = busy
        if not self.is_busy():
            self.train_button.setEnabled(not busy)
        if busy:
            self.status_label.setText(
                "Finish or cancel the active power-flow study before training "
                "the GNN, so both calculations remain responsive."
            )

    def model_changed(self) -> None:
        """Discard results that no longer describe the editable network."""

        was_busy = self.is_busy()
        had_report = self._report is not None
        if was_busy:
            self._run_invalidated = True
            if self._worker:
                self._worker.cancel()
        self._clear_report()
        if was_busy:
            self.progress_bar.setFormat("Discarding stale run…")
            self.status_label.setText(
                "The network changed during training. That snapshot is being "
                "discarded; train again after the edit is complete."
            )
        elif had_report:
            self.status_label.setText(
                "The model changed after this experiment. The old metrics were "
                "cleared so they cannot be mistaken for the current network."
            )

    def reset_for_project(self) -> None:
        """Reset the lab when a different project replaces the current one."""

        was_busy = self.is_busy()
        if was_busy:
            self._run_invalidated = True
            if self._worker:
                self._worker.cancel()
        else:
            self._run_invalidated = False
        self._clear_report()
        if was_busy:
            self.progress_bar.setFormat("Discarding previous-project run…")
            self.status_label.setText(
                "A different project was opened. The experiment that started "
                "on the previous project is being discarded."
            )
        else:
            self.progress_bar.setValue(0)
            self.progress_bar.setFormat("Ready")
            self.status_label.setText(
                "Every label is produced live by the Newton-Raphson solver on "
                "a perturbed snapshot of this network."
            )

    def _clear_report(self) -> None:
        self._report = None
        self.loss_curve.reset()
        self.prediction_table.setRowCount(0)
        for card in (self.metric_v, self.metric_angle, self.metric_data):
            card.value_label.setText("—")
        self.explanation_view.setHtml(self._intro_html())

    def start_training(self) -> None:
        if self._worker_thread or self._external_study_busy:
            return
        try:
            # Snapshot before the worker starts. The background thread never
            # sees Qt objects or a project that the user can still mutate.
            project = ProjectService.snapshot(self._project_supplier())
        except Exception as exc:  # pragma: no cover - defensive UI guard
            self.status_label.setText(f"Could not snapshot the project: {exc}")
            return
        config = GNNConfig(
            scenarios=self.scenarios_input.value(),
            hidden_size=self.hidden_input.value(),
            message_passing_layers=self.layers_input.value(),
            epochs=self.epochs_input.value(),
            learning_rate=float(self.rate_input.currentText()),
        )
        self._worker_thread = QThread(self)
        self._worker = GNNTrainWorker(project, config)
        self._worker.moveToThread(self._worker_thread)
        self._worker_thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.loss_point.connect(self._on_loss_point)
        self._worker.result_ready.connect(self._on_result)
        self._worker.cancelled.connect(self._on_cancelled)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(self._worker_thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker_thread.finished.connect(self._thread_finished)
        self._run_invalidated = False
        self._clear_report()
        self.train_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("Generating physics-labeled scenarios…")
        self.status_label.setText(
            "Stage 1: solve perturbed scenarios with Newton-Raphson. "
            "Stage 2: train the message-passing network on those labels."
        )
        self.busy_changed.emit(True)
        self._worker_thread.start()

    def cancel_training(self) -> None:
        if self._worker:
            self._worker.cancel()
            self.cancel_button.setEnabled(False)
            self.progress_bar.setFormat("Cancelling…")

    def _thread_finished(self) -> None:
        if self._worker_thread:
            self._worker_thread.deleteLater()
        self._worker_thread = None
        self._worker = None
        self.train_button.setEnabled(not self._external_study_busy)
        self.cancel_button.setEnabled(False)
        self.busy_changed.emit(False)

    # -------------------------------------------------------------- signals --
    def _on_progress(self, percent: int, message: str) -> None:
        if self._run_invalidated:
            return
        self.progress_bar.setValue(percent)
        self.progress_bar.setFormat(message)

    def _on_loss_point(
        self, epoch: int, train_loss: float, validation_loss: float
    ) -> None:
        if not self._run_invalidated:
            self.loss_curve.add_point(epoch, train_loss, validation_loss)

    def _on_cancelled(self) -> None:
        if self._run_invalidated:
            self.progress_bar.setFormat("Stale experiment discarded")
            return
        self.progress_bar.setFormat("Cancelled")
        self.status_label.setText(
            "The experiment was cancelled before enough physics scenarios "
            "were solved. No surrogate was trained."
        )

    def _on_failed(self, details: str) -> None:
        if self._run_invalidated:
            self.progress_bar.setFormat("Stale experiment discarded")
            return
        self.progress_bar.setFormat("Failed")
        summary = details.strip().splitlines()[-1] if details.strip() else "Unknown error"
        self.status_label.setText(f"The experiment failed: {summary}")

    def _on_result(self, report: GNNTrainingReport) -> None:
        if self._run_invalidated:
            self.progress_bar.setFormat("Stale experiment discarded")
            self.status_label.setText(
                "The completed result belonged to an earlier model snapshot "
                "and was discarded. Train again on the current network."
            )
            return
        self._report = report
        if not report.cancelled:
            self.progress_bar.setValue(100)
        self.progress_bar.setFormat(
            "Cancelled — partial result" if report.cancelled else "Experiment complete"
        )
        self.loss_curve.set_history(report.loss_history)
        self.metric_v.value_label.setText(f"{report.test_mae_v_pu:.4f} pu")
        self.metric_angle.value_label.setText(f"{report.test_mae_angle_deg:.3f}°")
        self.metric_data.value_label.setText(
            f"{report.converged_scenarios} solved "
            f"({report.train_count} train / {report.validation_count} val / "
            f"{report.test_count} test)"
        )
        self._fill_prediction_table(report)
        self.explanation_view.setHtml(self._report_html(report))
        notes = " ".join(report.messages)
        self.status_label.setText(
            f"Untouched-test accuracy for this run: |V| MAE "
            f"{report.test_mae_v_pu:.4f} pu "
            f"(worst {report.test_max_error_v_pu:.4f}), angle MAE "
            f"{report.test_mae_angle_deg:.3f}° (worst "
            f"{report.test_max_error_angle_deg:.3f}°). The Newton-Raphson "
            f"solver remains the trusted answer. {notes}"
        )

    # ------------------------------------------------------------ rendering --
    def _fill_prediction_table(self, report: GNNTrainingReport) -> None:
        rows = [*report.base_case_predictions, *report.hardest_test_predictions]
        self.prediction_table.setRowCount(0)
        for prediction in rows:
            row = self.prediction_table.rowCount()
            self.prediction_table.insertRow(row)
            is_slack = prediction.bus_name == report.slack_bus_name
            values = [
                prediction.case_label,
                prediction.bus_name + (" (slack)" if is_slack else ""),
                f"{prediction.actual_v_pu:.5f}",
                f"{prediction.predicted_v_pu:.5f}",
                f"{prediction.v_error_pu:.5f}",
                f"{prediction.actual_angle_deg:+.3f}",
                f"{prediction.predicted_angle_deg:+.3f}",
                f"{prediction.angle_error_deg:.3f}",
            ]
            muted = QColor("#64748b")
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 4:
                    item.setForeground(
                        muted
                        if is_slack
                        else self._error_color(prediction.v_error_pu, 0.005, 0.02)
                    )
                elif column == 7:
                    item.setForeground(
                        muted
                        if is_slack
                        else self._error_color(prediction.angle_error_deg, 0.25, 1.0)
                    )
                if is_slack:
                    item.setToolTip(
                        "The slack bus is a boundary condition the operator "
                        "fixes, so it is excluded from training loss and metrics."
                    )
                self.prediction_table.setItem(row, column, item)
        self.prediction_table.resizeColumnsToContents()

    @staticmethod
    def _error_color(value: float, good: float, poor: float) -> QColor:
        if value <= good:
            return QColor("#15803d")
        if value <= poor:
            return QColor("#b45309")
        return QColor("#b91c1c")

    @staticmethod
    def _intro_html() -> str:
        return """
        <style> h2, h3 { color:#7c3aed; } .notice { border:1px solid #a78bfa; padding:10px; margin:8px 0; } </style>
        <h2>Train a graph neural network on your own grid</h2>
        <div class="notice"><b>What this is:</b> an original, fully offline teaching experiment.
        The network below is a small message-passing GNN written in plain NumPy inside this
        application. It learns only from Newton-Raphson solutions of <i>your</i> network and it
        never replaces the physics solver.</div>
        <h3>The experiment pipeline</h3>
        <ol>
        <li><b>Sample:</b> loads and generation are randomly scaled to create many plausible
        operating scenarios of the network on the canvas.</li>
        <li><b>Solve:</b> each scenario is solved with the real Newton-Raphson solver.
        Converged solutions become training labels; divergent ones are discarded.</li>
        <li><b>Learn:</b> buses become nodes and branches become edges weighted by admittance
        magnitude. Each message-passing layer lets a bus combine its features with its
        electrical neighbors: H<sub>k</sub> = tanh(A<sub>hat</sub> H<sub>k-1</sub> W<sub>k</sub> + b<sub>k</sub>).</li>
        <li><b>Validate:</b> a separate split selects the best training epoch.</li>
        <li><b>Test:</b> a third split stays untouched until the selected model is
        evaluated once. It measures fixed-topology, same-distribution interpolation,
        not performance on every possible grid.</li>
        </ol>
        <p>Press <b>Train GNN Surrogate</b> to run the experiment on the current project.</p>
        """

    def _report_html(self, report: GNNTrainingReport) -> str:
        neighbor_rows = []
        matrix = np.array(report.adjacency_normalized)
        for i, name in enumerate(report.bus_names):
            neighbors = [
                f"{escape(report.bus_names[j])} (weight {matrix[i, j]:.3f})"
                for j in range(len(report.bus_names))
                if j != i and matrix[i, j] > 1e-9
            ]
            neighbor_rows.append(
                f"<tr><td><b>{escape(name)}</b></td>"
                f"<td>{', '.join(neighbors) or 'No electrical neighbors'}</td></tr>"
            )
        features = "".join(
            f"<li>{escape(item)}</li>" for item in report.feature_names
        )
        notes = "".join(f"<p><i>{escape(item)}</i></p>" for item in report.messages)
        return f"""
        <style>
          h2, h3 {{ color:#7c3aed; }}
          table {{ border-collapse:collapse; width:100%; }}
          th {{ background:#6d28d9; color:white; padding:6px; text-align:left; }}
          td {{ border-bottom:1px solid #64748b; padding:6px; vertical-align:top; }}
          .notice {{ border:1px solid #a78bfa; padding:10px; margin:8px 0; }}
        </style>
        <h2>What this experiment actually did</h2>
        <p><b>{report.converged_scenarios}</b> perturbed copies of this network were solved with
        Newton-Raphson ({report.train_count} used for training,
        {report.validation_count} for validation, and {report.test_count} kept as the
        untouched test split).
        A {report.message_passing_layers}-layer message-passing network with
        {report.hidden_size} hidden units per node trained for {report.epochs_run} epochs
        (Adam, learning rate {report.learning_rate:g}, seed {report.seed}); validation
        selected epoch {report.best_epoch}.</p>
        <div class="notice"><b>Test result:</b> on scenarios not inspected during this
        training run, the mean
        absolute voltage error is <b>{report.test_mae_v_pu:.4f} pu</b> (worst
        {report.test_max_error_v_pu:.4f} pu) and the mean absolute angle error is
        <b>{report.test_mae_angle_deg:.3f}&deg;</b> (worst
        {report.test_max_error_angle_deg:.3f}&deg;). A surrogate interpolates inside the sampled
        operating range on this fixed topology; it does not know physics outside it. Repeatedly
        tuning settings against this displayed test score also makes it less independent.
        The Newton-Raphson solver remains the trusted calculation.</div>
        <h3>Message-passing neighborhoods used by the network</h3>
        <p>Edge weights come from the Y-bus admittance magnitudes, normalized like a graph
        convolution (A<sub>hat</sub> = D<sup>-1/2</sup>(A + I)D<sup>-1/2</sup>). Strongly coupled buses
        exchange stronger messages.</p>
        <table><tr><th>Bus / node</th><th>Receives messages from</th></tr>
        {''.join(neighbor_rows)}</table>
        <h3>Input features per node</h3>
        <ul>{features}</ul>
        <p>The slack bus ({escape(report.slack_bus_name)}) is a known boundary condition, so it
        is masked out of the loss and the error metrics.</p>
        {notes}
        """
