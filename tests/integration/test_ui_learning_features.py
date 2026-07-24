import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QComboBox, QListView

from power_system_studio.app.application import create_application
from power_system_studio.domain.enums import PowerFlowMethod
from power_system_studio.domain.equipment import Bus
from power_system_studio.domain.project import NetworkProject
from power_system_studio.ui.main_window import MainWindow
from power_system_studio.ui.property_editor import PropertyEditor
from power_system_studio.ui.theme import Theme


def _application() -> QApplication:
    return QApplication.instance() or create_application([])


def test_main_window_exposes_grid_palette_themes_methods_and_graph_preview() -> None:
    _application()
    window = MainWindow()
    try:
        assert window.palette.count() == 10
        assert window.palette.viewMode() is QListView.ViewMode.IconMode
        assert window.output_tabs.count() == 6
        assert window.output_tabs.tabText(3) == "GNN Lab"
        assert not window.gnn_lab.is_busy()
        assert window.method_input.count() == len(PowerFlowMethod)

        window.method_input.setCurrentIndex(2)
        assert window._selected_power_flow_method() is PowerFlowMethod.DC_POWER_FLOW
        assert "voltage magnitude" in window.method_explanation.text()

        window._apply_theme(Theme.DARK)
        assert window.diagram._theme is Theme.DARK
        window._apply_theme(Theme.LIGHT)
        assert window.diagram._theme is Theme.LIGHT
        assert "buses are nodes" in window.graph_learning_view.toPlainText()
    finally:
        window.close()


def test_custom_voltage_entry_does_not_reuse_stale_preset_data() -> None:
    _application()
    project = NetworkProject(buses=[Bus(id="bus", nominal_kv=230.0)])
    editor = PropertyEditor(project)
    editor.show_equipment("bus")
    for row in range(editor.table.rowCount()):
        item = editor.table.item(row, 0)
        if item.data(Qt.ItemDataRole.UserRole) == "nominal_kv":
            combo = editor.table.cellWidget(row, 1)
            assert isinstance(combo, QComboBox)
            combo.setEditText("22 kV")
            break
    else:
        raise AssertionError("Nominal voltage row was not created")
    editor.apply()
    assert project.buses[0].nominal_kv == 22.0


def test_project_switch_clears_gnn_results() -> None:
    _application()
    window = MainWindow()
    try:
        panel = window.gnn_lab
        panel._report = object()  # type: ignore[assignment]
        panel.metric_v.value_label.setText("0.1234 pu")
        panel.metric_angle.value_label.setText("9.999°")
        panel.prediction_table.setRowCount(2)
        panel.loss_curve.add_point(1, 1.0, 1.1)

        window._set_project(NetworkProject(name="Replacement"), None)

        assert panel._report is None
        assert panel.metric_v.value_label.text() == "—"
        assert panel.metric_angle.value_label.text() == "—"
        assert panel.prediction_table.rowCount() == 0
        assert panel.loss_curve.points == []
    finally:
        window.close()


def test_invalidated_gnn_run_ignores_late_result() -> None:
    _application()
    window = MainWindow()
    try:
        panel = window.gnn_lab
        panel._run_invalidated = True
        sentinel = object()
        panel._on_result(sentinel)  # type: ignore[arg-type]
        assert panel._report is None
        assert "discarded" in panel.status_label.text()
    finally:
        window.close()
