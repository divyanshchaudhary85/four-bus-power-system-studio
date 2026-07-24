"""Professional dock-based main window for modeling and running studies."""

from __future__ import annotations

from html import escape
from pathlib import Path

from PySide6.QtCore import QThread, QTimer, Qt
from PySide6.QtGui import QAction, QActionGroup, QColor, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from power_system_studio.app.configuration import (
    APPLICATION_NAME,
    APPLICATION_VERSION,
    PROJECT_EXTENSION,
    user_data_directory,
)
from power_system_studio.domain.enums import (
    PowerFlowMethod,
    ShuntKind,
    StudyStatus,
    SwitchKind,
)
from power_system_studio.domain.project import NetworkProject
from power_system_studio.domain.results import LoadFlowResult
from power_system_studio.domain.validation import Severity
from power_system_studio.persistence.project_serializer import ProjectSerializer
from power_system_studio.services.education_service import explain_load_flow
from power_system_studio.services.graph_learning_service import graph_learning_explanation
from power_system_studio.services.project_service import ProjectService
from power_system_studio.services.validation_service import ValidationService
from power_system_studio.ui.diagram import ComponentPalette, DiagramView
from power_system_studio.ui.educational_content import component_lesson
from power_system_studio.ui.gnn_lab import GNNLabPanel
from power_system_studio.ui.property_editor import PropertyEditor
from power_system_studio.ui.resources import component_icon
from power_system_studio.ui.study_worker import LoadFlowWorker
from power_system_studio.ui.theme import Theme, apply_theme, current_theme


class MainWindow(QMainWindow):
    """Coordinate the model editor, services, worker thread, and result views."""

    def __init__(self):
        super().__init__()
        self.project = ProjectService.new_project()
        self.current_path: Path | None = None
        self.dirty = False
        self.last_result: LoadFlowResult | None = None
        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []
        self._worker_thread: QThread | None = None
        self._worker: LoadFlowWorker | None = None
        self._theme = current_theme()
        self.setWindowTitle(APPLICATION_NAME)
        self.resize(1500, 920)
        self.setDockOptions(
            QMainWindow.DockOption.AllowNestedDocks
            | QMainWindow.DockOption.AllowTabbedDocks
            | QMainWindow.DockOption.AnimatedDocks
        )
        self._create_actions()
        self._create_central_canvas()
        self._create_left_dock()
        self._create_property_dock()
        self._create_output_dock()
        self._create_menus()
        self._create_toolbar()
        self._create_status_bar()
        self._connect_signals()
        self._refresh_project_views()

        self.autosave_timer = QTimer(self)
        self.autosave_timer.setInterval(120_000)
        self.autosave_timer.timeout.connect(self._autosave)
        self.autosave_timer.start()

    def _create_actions(self) -> None:
        self.new_action = QAction("&New Project", self, shortcut=QKeySequence.StandardKey.New)
        self.open_action = QAction("&Openâ€¦", self, shortcut=QKeySequence.StandardKey.Open)
        self.save_action = QAction("&Save", self, shortcut=QKeySequence.StandardKey.Save)
        self.save_as_action = QAction("Save &Asâ€¦", self, shortcut=QKeySequence.StandardKey.SaveAs)
        self.exit_action = QAction("E&xit", self, shortcut=QKeySequence.StandardKey.Quit)
        self.undo_action = QAction("&Undo", self, shortcut=QKeySequence.StandardKey.Undo)
        self.redo_action = QAction("&Redo", self, shortcut=QKeySequence.StandardKey.Redo)
        self.delete_action = QAction("&Delete Selection", self, shortcut=QKeySequence.StandardKey.Delete)
        self.validate_action = QAction("&Validate Model", self, shortcut="F7")
        self.run_action = QAction("Run &Power Flow", self, shortcut="F5")
        self.ybus_action = QAction("View &Y-bus Matrix", self)
        self.explain_action = QAction("&Explain This Study", self)
        self.about_action = QAction("&About", self)
        self.light_theme_action = QAction("Light", self, checkable=True)
        self.dark_theme_action = QAction("Dark", self, checkable=True)
        self.theme_action_group = QActionGroup(self)
        self.theme_action_group.setExclusive(True)
        self.theme_action_group.addAction(self.light_theme_action)
        self.theme_action_group.addAction(self.dark_theme_action)
        self.light_theme_action.setChecked(self._theme is Theme.LIGHT)
        self.dark_theme_action.setChecked(self._theme is Theme.DARK)

    def _create_central_canvas(self) -> None:
        self.diagram = DiagramView(self.project)
        self.setCentralWidget(self.diagram)

    def _create_left_dock(self) -> None:
        self.left_dock = QDockWidget("Model", self)
        self.left_dock.setObjectName("modelDock")
        tabs = QTabWidget()
        palette_page = QWidget()
        palette_layout = QVBoxLayout(palette_page)
        instruction = QLabel(
            "Drag a bus onto the canvas. Drop bus equipment near a bus. "
            "For a branch, Ctrl-select two buses first."
        )
        instruction.setWordWrap(True)
        palette_layout.addWidget(instruction)
        self.palette = ComponentPalette()
        palette_layout.addWidget(self.palette, 1)
        guide = QWidget()
        guide.setObjectName("componentGuide")
        guide_layout = QVBoxLayout(guide)
        guide_layout.setContentsMargins(10, 8, 10, 8)
        guide_heading = QHBoxLayout()
        self.palette_guide_icon = QLabel()
        self.palette_guide_icon.setFixedSize(38, 38)
        self.palette_guide_title = QLabel("Component guide")
        self.palette_guide_title.setWordWrap(True)
        self.palette_guide_title.setStyleSheet("font-weight:700; font-size:13px;")
        guide_heading.addWidget(self.palette_guide_icon)
        guide_heading.addWidget(self.palette_guide_title, 1)
        guide_layout.addLayout(guide_heading)
        self.palette_guide = QTextBrowser()
        self.palette_guide.setMaximumHeight(205)
        self.palette_guide.setMinimumHeight(150)
        guide_layout.addWidget(self.palette_guide)
        palette_layout.addWidget(guide)
        tabs.addTab(palette_page, "Components")
        explorer_page = QWidget()
        explorer_layout = QVBoxLayout(explorer_page)
        self.project_overview = QTextBrowser()
        self.project_overview.setMaximumHeight(150)
        self.project_overview.setObjectName("componentGuide")
        explorer_layout.addWidget(self.project_overview)
        self.explorer = QListWidget()
        explorer_layout.addWidget(self.explorer, 1)
        tabs.addTab(explorer_page, "Project Explorer")
        self.left_dock.setWidget(tabs)
        self.left_dock.setMinimumWidth(325)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.left_dock)

    def _create_property_dock(self) -> None:
        self.property_dock = QDockWidget("Properties", self)
        self.property_dock.setObjectName("propertyDock")
        self.property_editor = PropertyEditor(self.project)
        self.property_dock.setWidget(self.property_editor)
        self.property_dock.setMinimumWidth(430)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.property_dock)

    def _create_output_dock(self) -> None:
        self.output_dock = QDockWidget("Studies and Output", self)
        self.output_dock.setObjectName("outputDock")
        container = QWidget()
        layout = QVBoxLayout(container)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Method"))
        self.method_input = QComboBox()
        for method in PowerFlowMethod:
            self.method_input.addItem(method.value, method)
        self.method_input.setToolTip(
            "Newton-Raphson: robust nonlinear AC solution.\n"
            "Gauss-Seidel: slower sequential AC method for learning.\n"
            "DC Power Flow: fast linear active-power/angle approximation."
        )
        controls.addWidget(self.method_input)
        controls.addWidget(QLabel("Tolerance"))
        self.tolerance_input = QDoubleSpinBox()
        self.tolerance_input.setDecimals(10)
        self.tolerance_input.setRange(1e-10, 1e-2)
        self.tolerance_input.setValue(1e-8)
        self.tolerance_input.setSingleStep(1e-8)
        self.tolerance_input.setToolTip(
            "The largest remaining per-unit power-balance error allowed before an AC solution is accepted."
        )
        controls.addWidget(self.tolerance_input)
        controls.addWidget(QLabel("Maximum iterations"))
        self.iterations_input = QSpinBox()
        self.iterations_input.setRange(1, 500)
        self.iterations_input.setValue(30)
        self.iterations_input.setToolTip(
            "Safety limit on corrections or sweeps; it prevents a difficult case from running forever."
        )
        controls.addWidget(self.iterations_input)
        self.validate_button = QPushButton("Validate")
        self.run_button = QPushButton("Run && Explain Power Flow")
        self.run_button.setObjectName("runStudyButton")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        controls.addWidget(self.validate_button)
        controls.addWidget(self.run_button)
        controls.addWidget(self.cancel_button)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 30)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("Ready")
        controls.addWidget(self.progress_bar, 1)
        layout.addLayout(controls)
        self.method_explanation = QLabel()
        self.method_explanation.setWordWrap(True)
        self.method_explanation.setObjectName("hintText")
        layout.addWidget(self.method_explanation)

        self.output_tabs = QTabWidget()
        results_tabs = QTabWidget()
        self.bus_table = self._table(
            ["Bus", "Voltage (pu)", "Angle (deg)", "P injection (MW)", "Q injection (MVAr)", "Limit"]
        )
        self.branch_table = self._table(
            ["Branch", "From", "To", "P from (MW)", "Q from (MVAr)", "P loss (MW)", "Loading (%)", "Limit"]
        )
        self.iteration_table = self._table(
            ["Iteration", "Max mismatch (pu)", "PV buses", "PQ buses", "Solver note"]
        )
        results_tabs.addTab(self.bus_table, "Bus Results")
        results_tabs.addTab(self.branch_table, "Branch Results")
        results_tabs.addTab(self.iteration_table, "Iterations")
        self.output_tabs.addTab(results_tabs, "Results")
        self.study_explanation = QTextBrowser()
        self.study_explanation.setHtml(
            "<h2>What Happened in the Grid?</h2>"
            "<p>Run a valid power flow and this page will explain the solved grid from first principles using your actual numbers.</p>"
            "<p>It will clearly distinguish what the selected method calculated from what it assumed.</p>"
        )
        self.output_tabs.addTab(self.study_explanation, "What Happened?")
        self.graph_learning_view = QTextBrowser()
        self.output_tabs.addTab(self.graph_learning_view, "Graph Learning")
        self.gnn_lab = GNNLabPanel(lambda: self.project)
        self.gnn_lab.busy_changed.connect(self._gnn_busy_changed)
        self.output_tabs.addTab(self.gnn_lab, "GNN Lab")
        self.validation_table = self._table(
            ["Severity", "Code", "Message", "Suggested action"]
        )
        self.output_tabs.addTab(self.validation_table, "Validation")
        self.calculation_log = QTextBrowser()
        self.calculation_log.setPlaceholderText("Calculation diagnostics appear here.")
        self.output_tabs.addTab(self.calculation_log, "Calculation Log")
        layout.addWidget(self.output_tabs, 1)
        self.output_dock.setWidget(container)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.output_dock)
        self.resizeDocks([self.output_dock], [320], Qt.Orientation.Vertical)
        self.resizeDocks(
            [self.left_dock, self.property_dock],
            [360, 480],
            Qt.Orientation.Horizontal,
        )

    @staticmethod
    def _table(headers: list[str]) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.horizontalHeader().setStretchLastSection(True)
        return table

    def _create_menus(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        file_menu.addActions([self.new_action, self.open_action, self.save_action, self.save_as_action])
        samples = file_menu.addMenu("Open Sample")
        sample_directory = Path(__file__).resolve().parents[2] / "examples"
        for label, filename in (
            ("Two-bus Source and Load", "two_bus_source_load.psstudio.json"),
            ("Three-bus Generator System", "three_bus_generator.psstudio.json"),
            ("Four-bus Meshed System", "four_bus_meshed.psstudio.json"),
            ("Four-bus Shunt Compensation", "four_bus_shunt_compensation.psstudio.json"),
            ("Four-bus State Estimation", "four_bus_state_estimation.psstudio.json"),
            ("Four-bus Contingency", "four_bus_contingency.psstudio.json"),
            ("Transformer Tap Demonstration", "transformer_tap_control.psstudio.json"),
            ("Multi-Voltage Graph-Learning Demo", "graph_learning_grid_demo.psstudio.json"),
            ("GNN Surrogate Lab Demo", "gnn_surrogate_demo.psstudio.json"),
            ("Invalid Open-Breaker Case", "open_breaker_invalid.psstudio.json"),
        ):
            action = samples.addAction(label)
            action.triggered.connect(lambda checked=False, path=sample_directory / filename: self._open_path(path))
        file_menu.addSeparator()
        file_menu.addAction(self.exit_action)

        edit_menu = self.menuBar().addMenu("&Edit")
        edit_menu.addActions([self.undo_action, self.redo_action, self.delete_action])
        view_menu = self.menuBar().addMenu("&View")
        view_menu.addActions(
            [self.left_dock.toggleViewAction(), self.property_dock.toggleViewAction(), self.output_dock.toggleViewAction()]
        )
        appearance_menu = view_menu.addMenu("Appearance")
        appearance_menu.addActions([self.light_theme_action, self.dark_theme_action])
        model_mãµ¶‰Ëkºwµç@€€€€€€€€Í•±˜¹¥Ñ•É…Ñ¥½¹}Ñ…‰±”¹¥¹Í•ÉÑI½Ü¡É½Ü¤(€€€€€€€€€€€Í•±˜¹}Í•Ñ}É½Ü (€€€€€€€€€€€€€€€Í•±˜¹¥Ñ•É…Ñ¥½¹}Ñ…‰±”°(€€€€€€€€€€€€€€€É½Ü°(€€€€€€€€€€€€€€€l(€€€€€€€€€€€€€€€€€€€ÍÑÈ¡¥Ñ•É…Ñ¥½¸¹¥Ñ•É…Ñ¥½¸¤°(€€€€€€€€€€€€€€€€€€€˜‰í¥Ñ•É…Ñ¥½¸¹µ…á¥µÕµ}µ¥Íµ…Ñ¡}ÁÔè¸á•ôˆ°(€€€€€€€€€€€€€€€€€€€€ˆ°€ˆ¹©½¥¸¡¥Ñ•É…Ñ¥½¸¹ÁÙ}‰ÕÍ•Ì¤°(€€€€€€€€€€€€€€€€€€€€ˆ°€ˆ¹©½¥¸¡¥Ñ•É…Ñ¥½¸¹ÁÅ}‰ÕÍ•Ì¤°(€€€€€€€€€€€€€€€€€€€¥Ñ•É…Ñ¥½¸¹¹½Ñ”°(€€€€€€€€€€€€€€€t°(€€€€€€€€€€€€€€€…±Í”°(€€€€€€€€€€€€¤(€€€€€€€™½ÈÑ…‰±”¥¸€¡Í•±˜¹‰ÕÍ}Ñ…‰±”°Í•±˜¹‰É…¹¡}Ñ…‰±”°Í•±˜¹¥Ñ•É…Ñ¥½¹}Ñ…‰±”¤è(€€€€€€€€€€€Ñ…‰±”¹É•Í¥é•½±Õµ¹ÍQ½½¹Ñ•¹ÑÌ ¤((€€€ÍÑ…Ñ¥µ•Ñ¡½(€€€‘•˜}Í•Ñ}É½Ü¡Ñ…‰±”èEQ…‰±•]¥‘•Ğ°É½Üè¥¹Ğ°Ù…±Õ•Ìè±¥ÍÑmÍÑÉt°…‰¹½Éµ…°è‰½½°¤€´ø9½¹”è(€€€€€€€™½È½±Õµ¸°Ù…±Õ”¥¸•¹Õµ•É…Ñ”¡Ù…±Õ•Ì¤è(€€€€€€€€€€€¥Ñ•´€ôEQ…‰±•]¥‘•Ñ%Ñ•´¡Ù…±Õ”¤(€€€€€€€€€€€¥˜…‰¹½Éµ…°è(€€€€€€€€€€€€€€€¥Ñ•´¹Í•Ñ½É•É½Õ¹¡E½±½È ˆˆäÅŒÅŒˆ¤¤(€€€€€€€€€€€Ñ…‰±”¹Í•Ñ%Ñ•´¡É½Ü°½±Õµ¸°¥Ñ•´¤((€€€‘•˜}ÁÕÍ¡}Õ¹‘¼¡Í•±˜¤€´ø9½¹”è(€€€€€€€Í•±˜¹Õ¹‘½}ÍÑ…¬¹…ÁÁ•¹¡AÉ½©•ÑM•É¥…±¥é•È¹Ñ½}‘¥Ğ¡Í•±˜¹ÁÉ½©•Ğ¤¤(€€€€€€€Í•±˜¹Õ¹‘½}ÍÑ…¬€ôÍ•±˜¹Õ¹‘½}ÍÑ…­l´ÄÀÀét(€€€€€€€Í•±˜¹É•‘½}ÍÑ…¬¹±•…È ¤(€€€€€€€Í•±˜¹}ÕÁ‘…Ñ•}Õ¹‘½}…Ñ¥½¹Ì ¤((€€€‘•˜Õ¹‘¼¡Í•±˜¤€´ø9½¹”è(€€€€€€€¥˜¹½ĞÍ•±˜¹Õ¹‘½}ÍÑ…¬è(€€€€€€€€€€€É•ÑÕÉ¸(€€€€€€€Í•±˜¹É•‘½}ÍÑ…¬¹…ÁÁ•¹¡AÉ½©•ÑM•É¥…±¥é•È¹Ñ½}‘¥Ğ¡Í•±˜¹ÁÉ½©•Ğ¤¤(€€€€€€€Í•±˜¹ÁÉ½©•Ğ€ôAÉ½©•ÑM•É¥…±¥é•È¹™É½µ}‘¥Ğ¡Í•±˜¹Õ¹‘½}ÍÑ…¬¹Á½À ¤¤(€€€€€€€Í•±˜¹}É•Á±…•}ÁÉ½©•Ñ}É•™•É•¹•Ì ¤(€€€€€€€Í•±˜¹}µ½‘•±}¡…¹• ¤((€€€‘•˜É•‘¼¡Í•±˜¤€´ø9½¹”è(€€€€€€€¥˜¹½ĞÍ•±˜¹É•‘½}ÍÑ…¬è(€€€€€€€€€€€É•ÑÕÉ¸(€€€€€€€Í•±˜¹Õ¹‘½}ÍÑ…¬¹…ÁÁ•¹¡AÉ½©•ÑM•É¥…±¥é•È¹Ñ½}‘¥Ğ¡Í•±˜¹ÁÉ½©•Ğ¤¤(€€€€€€€Í•±˜¹ÁÉ½©•Ğ€ôAÉ½©•ÑM•É¥…±¥é•È¹™É½µ}‘¥Ğ¡Í•±˜¹É•‘½}ÍÑ…¬¹Á½À ¤¤(€€€€€€€Í•±˜¹}É•Á±…•}ÁÉ½©•Ñ}É•™•É•¹•Ì ¤(€€€€€€€Í•±˜¹}µ½‘•±}¡…¹• ¤((€€€‘•˜}É•Á±…•}ÁÉ½©•Ñ}É•™•É•¹•Ì¡Í•±˜¤€´ø9½¹”è(€€€€€€€Í•±˜¹‘¥…É…´¹Í•Ñ}ÁÉ½©•Ğ¡Í•±˜¹ÁÉ½©•Ğ¤(€€€€€€€Í•±˜¹ÁÉ½Á•ÉÑå}•‘¥Ñ½È¹Í•Ñ}ÁÉ½©•Ğ¡Í•±˜¹ÁÉ½©•Ğ¤(€€€€€€€Í•±˜¹±…ÍÑ}É•ÍÕ±Ğ€ô9½¹”((€€€‘•˜}Í•Ñ}ÁÉ½©•Ğ¡Í•±˜°ÁÉ½©•Ğè9•Ñİ½É­AÉ½©•Ğ°Á…Ñ èA…Ñ ğ9½¹”¤€´ø9½¹”è(€€€€€€€Í•±˜¹ÁÉ½©•Ğ€ôÁÉ½©•Ğ(€€€€€€€Í•±˜¹ÕÉÉ•¹Ñ}Á…Ñ €ôÁ…Ñ (€€€€€€€Í•±˜¹‘¥ÉÑä€ô…±Í”(€€€€€€€Í•±˜¹Õ¹‘½}ÍÑ…¬¹±•…È ¤(€€€€€€€Í•±˜¹É•‘½}ÍÑ…¬¹±•…È ¤(€€€€€€€Í•±˜¹}É•Á±…•}ÁÉ½©•Ñ}É•™•É•¹•Ì ¤(€€€€€€€Í•±˜¹¹¹}±…ˆ¹É•Í•Ñ}™½É}ÁÉ½©•Ğ ¤(€€€€€€€Í•±˜¹ÍÑÕ‘å}•áÁ±…¹…Ñ¥½¸¹Í•Ñ!Ñµ° (€€€€€€€€€€€€ˆñ ÈùI•…‘ä™½È„¹•Ü•áÁ•É¥µ•¹Ğğ½ Èøˆ(€€€€€€€€€€€€ˆñÀù¡½½Í”„Á½İ•Èµ™±½Üµ•Ñ¡½°Ù…±¥‘…Ñ”°…¹ÉÕ¸¥Ğ¸Q¡”]¡…Ğ!…ÁÁ•¹•Á…”İ¥±°Ñ¡•¸•áÁ±…¥¸Ñ¡¥ÌÁÉ½©•ĞÌ…ÑÕ…°•±•ÑÉ¥…°‰•¡…Ù¥½È¸ğ½Àøˆ(€€€€€€€€¤(€€€€€€€Í•±˜¹}É•™É•Í¡}ÁÉ½©•Ñ}Ù¥•İÌ ¤((€€€‘•˜}µ½‘•±}¡…¹•¡Í•±˜¤€´ø9½¹”è(€€€€€€€Í•±˜¹‘¥ÉÑä€ôQÉÕ”(€€€€€€€Í•±˜¹±…ÍÑ}É•ÍÕ±Ğ€ô9½¹”(€€€€€€€Í•±˜¹‘¥…É…´¹Í•Ñ}É•ÍÕ±ÑÌ¡9½¹”¤(€€€€€€€Í•±˜¹¹¹}±…ˆ¹µ½‘•±}¡…¹• ¤(€€€€€€€Í•±˜¹ÍÑÕ‘å}•áÁ±…¹…Ñ¥½¸¹Í•Ñ!Ñµ° (€€€€€€€€€€€€ˆñ Èù5½‘•°¡…¹•ğ½ ÈøñÀùIÕ¸Á½İ•È™±½Ü……¥¸Ñ¼•¹•É…Ñ”„™¥ÉÍĞµÁÉ¥¹¥Á±•Ì•áÁ±…¹…Ñ¥½¸™½ÈÑ¡”¹•Ü•±•ÑÉ¥…°ÍÑ…Ñ”¸ğ½Àøˆ(€€€€€€€€¤(€€€€€€€Í•±˜¹}É•™É•Í¡}ÁÉ½©•Ñ}Ù¥•İÌ ¤((€€€‘•˜}ÁÉ½Á•ÉÑå}…ÁÁ±¥•¡Í•±˜°•ÅÕ¥Áµ•¹Ñ}¥èÍÑÈ¤€´ø9½¹”è(€€€€€€€Í•±˜¹}µ½‘•±}¡…¹• ¤(€€€€€€€Í•±˜¹ÁÉ½Á•ÉÑå}•‘¥Ñ½È¹Í¡½İ}•ÅÕ¥Áµ•¹Ğ¡•ÅÕ¥Áµ•¹Ñ}¥¤((€€€‘•˜}É•™É•Í¡}ÁÉ½©•Ñ}Ù¥•İÌ¡Í•±˜¤€´ø9½¹”è(€€€€€€€Í•±˜¹•áÁ±½É•È¹±•…È ¤(€€€€€€€™½È•ÅÕ¥Áµ•¹Ğ¥¸Í•±˜¹ÁÉ½©•Ğ¹…±±}•ÅÕ¥Áµ•¹Ğ ¤è(€€€€€€€€€€€¥Ñ•´€ôE1¥ÍÑ]¥‘•Ñ%Ñ•´¡˜‰íÑåÁ”¡•ÅÕ¥Áµ•¹Ğ¤¹}}¹…µ•}}ôèí•ÅÕ¥Áµ•¹Ğ¹¹…µ•ôˆ¤(€€€€€€€€€€€¥Ñ•´¹Í•Ñ…Ñ„¡EĞ¹%Ñ•µ…Ñ…I½±”¹UÍ•ÉI½±”°•ÅÕ¥Áµ•¹Ğ¹¥¤(€€€€€€€€€€€¥Ñ•´¹Í•Ñ%½¸¡½µÁ½¹•¹Ñ}¥½¸¡Í•±˜¹}•ÅÕ¥Áµ•¹Ñ}½µÁ½¹•¹Ñ}ÑåÁ”¡•ÅÕ¥Áµ•¹Ğ¤°€ÌÈ¤¤(€€€€€€€€€€€Í•±˜¹•áÁ±½É•È¹…‘‘%Ñ•´¡¥Ñ•´¤(€€€€€€€Ù½±Ñ…•}±•Ù•±Ì€ôÍ½ÉÑ• (€€€€€€€€€€€í‰ÕÌ¹¹½µ¥¹…±}­Ø™½È‰ÕÌ¥¸Í•±˜¹ÁÉ½©•Ğ¹‰ÕÍ•Ì¥˜‰ÕÌ¹¥¹}Í•ÉÙ¥•ô(€€€€€€€€¤(€€€€€€€Ù½±Ñ…•}Ñ•áĞ€ô€ˆ°€ˆ¹©½¥¸¡˜‰íÙ…±Õ”éô­Xˆ™½ÈÙ…±Õ”¥¸Ù½±Ñ…•}±•Ù•±Ì¤½È€‰9½¹”å•Ğˆ(€€€€€€€‘•ÍÉ¥ÁÑ¥½¸€ô€ (€€€€€€€€€€€•Í…Á”¡Í•±˜¹ÁÉ½©•Ğ¹‘•ÍÉ¥ÁÑ¥½¸¤(€€€€€€€€€€€¥˜Í•±˜¹ÁÉ½©•Ğ¹‘•ÍÉ¥ÁÑ¥½¸(€€€€€€€€€€€•±Í”€‰9¼ÁÉ½©•Ğ¹½Ñ”ÍÕÁÁ±¥•¸ˆ(€€€€€€€€¤(€€€€€€€Í•±˜¹ÁÉ½©•Ñ}½Ù•ÉÙ¥•Ü¹Í•Ñ!Ñµ° (€€€€€€€€€€€˜ˆñˆùí•Í…Á”¡Í•±˜¹ÁÉ½©•Ğ¹¹…µ”¥ôğ½ˆøñ‰Èøˆ(€€€€€€€€€€€˜‰í‘•ÍÉ¥ÁÑ¥½¹ôñ‰Èøñ‰Èøˆ(€€€€€€€€€€€˜ˆñˆùMåÍÑ•´‰…Í”èğ½ˆøíÍ•±˜¹ÁÉ½©•Ğ¹ÍåÍÑ•µ}‰…Í•}µÙ„éô5Y€™¹‰ÍÀì€ˆ(€€€€€€€€€€€˜ˆñˆù	ÕÍ•Ìèğ½ˆøí±•¸¡Í•±˜¹ÁÉ½©•Ğ¹‰ÕÍ•Ì¥ô¼Ğñ‰Èøˆ(€€€€€€€€€€€˜ˆñˆùY½±Ñ…”±•Ù•±Ìèğ½ˆøí•Í…Á”¡Ù½±Ñ…•}Ñ•áĞ¥ôˆ(€€€€€€€€¤(€€€€€€€Í•±˜¹}É•™É•Í¡}É…Á¡}±•…É¹¥¹}Ù¥•Ü ¤(€€€€€€€Í•±˜¹}ÕÁ‘…Ñ•}Ñ¥Ñ±” ¤(€€€€€€€Í•±˜¹}ÕÁ‘…Ñ•}Õ¹‘½}…Ñ¥½¹Ì ¤((€€€‘•˜}•áÁ±½É•É}Í•±•Ñ•¡Í•±˜¤€´ø9½¹”è(€€€€€€€Í•±•Ñ•€ôÍ•±˜¹•áÁ±½É•È¹Í•±•Ñ•‘%Ñ•µÌ ¤(€€€€€€€¥˜Í•±•Ñ•è(€€€€€€€€€€€Í•±˜¹ÁÉ½Á•ÉÑå}•‘¥Ñ½È¹Í¡½İ}•ÅÕ¥Áµ•¹Ğ¡ÍÑÈ¡Í•±•Ñ•‘lÁt¹‘…Ñ„¡EĞ¹%Ñ•µ…Ñ…I½±”¹UÍ•ÉI½±”¤¤¤((€€€‘•˜}Í¡½İ}Á…±•ÑÑ•}±•ÍÍ½¸¡Í•±˜°¥Ñ•´èE1¥ÍÑ]¥‘•Ñ%Ñ•´ğ9½¹”¤€´ø9½¹”è(€€€€€€€¥˜¥Ñ•´¥Ì9½¹”è(€€€€€€€€€€€É•ÑÕÉ¸(€€€€€€€½µÁ½¹•¹Ñ}ÑåÁ”€ôÍÑÈ¡¥Ñ•´¹‘…Ñ„¡EĞ¹%Ñ•µ…Ñ…I½±”¹UÍ•ÉI½±”¤¤(€€€€€€€±•ÍÍ½¸€ô½µÁ½¹•¹Ñ}±•ÍÍ½¸¡½µÁ½¹•¹Ñ}ÑåÁ”¤(€€€€€€€Í•±˜¹Á…±•ÑÑ•}Õ¥‘•}¥½¸¹Í•ÑA¥áµ…À¡½µÁ½¹•¹Ñ}¥½¸¡½µÁ½¹•¹Ñ}ÑåÁ”°€Ìà¤¹Á¥áµ…À Ìà°€Ìà¤¤(€€€€€€€Í•±˜¹Á…±•ÑÑ•}Õ¥‘•}Ñ¥Ñ±”¹Í•ÑQ•áĞ¡±•ÍÍ½¸¹Ñ¥Ñ±”¤(€€€€€€€Í•±˜¹Á…±•ÑÑ•}Õ¥‘”¹Í•Ñ!Ñµ°¡±•ÍÍ½¸¹Á…±•ÑÑ•}¡Ñµ° ¤¤((€€€‘•˜}…ÁÁ±å}Ñ¡•µ”¡Í•±˜°Ñ¡•µ”èQ¡•µ”¤€´ø9½¹”è(€€€€€€€…ÁÁ±¥…Ñ¥½¸€ôEÁÁ±¥…Ñ¥½¸¹¥¹ÍÑ…¹” ¤(€€€€€€€¥˜…ÁÁ±¥…Ñ¥½¸¥Ì9½¹”è(€€€€€€€€€€€É•ÑÕÉ¸(€€€€€€€Í•±˜¹}Ñ¡•µ”€ôÑ¡•µ”(€€€€€€€…ÁÁ±å}Ñ¡•µ”¡…ÁÁ±¥…Ñ¥½¸°Ñ¡•µ”¤(€€€€€€€Í•±˜¹±¥¡Ñ}Ñ¡•µ•}…Ñ¥½¸¹Í•Ñ¡•­•¡Ñ¡•µ”¥ÌQ¡•µ”¹1%!P¤(€€€€€€€Í•±˜¹‘…É­}Ñ¡•µ•}…Ñ¥½¸¹Í•Ñ¡•­•¡Ñ¡•µ”¥ÌQ¡•µ”¹I,¤(€€€€€€€Í•±˜¹‘¥…É…´¹Í•Ñ}Ñ¡•µ”¡Ñ¡•µ”¤(€€€€€€€Í•±˜¹ÍÑ…ÑÕÍ	…È ¤¹Í¡½İ5•ÍÍ…”¡˜‰íÑ¡•µ”¹Ù…±Õ•ôÑ¡•µ”…ÁÁ±¥•¸ˆ°€ÌÀÀÀ¤((€€€‘•˜}µ•Ñ¡½‘}¡…¹•¡Í•±˜¤€´ø9½¹”è(€€€€€€€µ•Ñ¡½€ôÍ•±˜¹}Í•±•Ñ•‘}Á½İ•É}™±½İ}µ•Ñ¡½ ¤(€€€€€€€¥Í}‘Œ€ôµ•Ñ¡½¥ÌA½İ•É±½İ5•Ñ¡½¹}A=]I}1=\(€€€€€€€Í•±˜¹¥Ñ•É…Ñ¥½¹Í}¥¹ÁÕĞ¹Í•Ñ¹…‰±•¡¹½Ğ¥Í}‘Œ¤(€€€€€€€Í•±˜¹Ñ½±•É…¹•}¥¹ÁÕĞ¹Í•Ñ¹…‰±•¡¹½Ğ¥Í}‘Œ¤(€€€€€€€¥˜µ•Ñ¡½¥ÌA½İ•É±½İ5•Ñ¡½¹UMM}M%0…¹Í•±˜¹¥Ñ•É…Ñ¥½¹Í}¥¹ÁÕĞ¹Ù…±Õ” ¤€ôô€ÌÀè(€€€€€€€€€€€Í•±˜¹¥Ñ•É…Ñ¥½¹Í}¥¹ÁÕĞ¹Í•ÑY…±Õ” ÄÀÀ¤(€€€€€€€•±¥˜µ•Ñ¡½¥ÌA½İ•É±½İ5•Ñ¡½¹9]Q=9}IA!M=8…¹Í•±˜¹¥Ñ•É…Ñ¥½¹Í}¥¹ÁÕĞ¹Ù…±Õ” ¤€ôô€ÄÀÀè(€€€€€€€€€€€Í•±˜¹¥Ñ•É…Ñ¥½¹Í}¥¹ÁÕĞ¹Í•ÑY…±Õ” ÌÀ¤(€€€€€€€Í•±˜¹ÉÕ¹}‰ÕÑÑ½¸¹Í•ÑQ•áĞ¡˜‰IÕ¸€˜˜áÁ±…¥¸íµ•Ñ¡½¹Ù…±Õ•ôˆ¤(€€€€€€€µ•Ñ¡½‘}¹½Ñ•Ì€ôì(€€€€€€€€€€€A½İ•É±½İ5•Ñ¡½¹9]Q=9}IA!M=8è€ (€€€€€€€€€€€€€€€€‰Õ±°¹½¹±¥¹•…ÈÍ½±ÕÑ¥½¸¸	•ÍĞ‘•™…Õ±Ğ™½ÈÙ½±Ñ…•Ì°5YÈ°±½ÍÍ•Ì°…¹±¥µ¥Ğ¡•­Ì¸ˆ(€€€€€€€€€€€€¤°(€€€€€€€€€€€A½İ•É±½İ5•Ñ¡½¹UMM}M%0è€ (€€€€€€€€€€€€€€€€‰M•ÅÕ•¹Ñ¥…°¹½¹±¥¹•…ÈÍ½±ÕÑ¥½¸¸M±½İ•È°‰ÕĞÕÍ•™Õ°™½Èİ…Ñ¡¥¹œ‰ÕÌÙ½±Ñ…•ÌÍ•ÑÑ±”Íİ••À‰äÍİ••À¸ˆ(€€€€€€€€€€€€¤°(€€€€€€€€€€€A½İ•É±½İ5•Ñ¡½¹}A=]I}1=\è€ (€€€€€€€€€€€€€€€€‰=¹”±¥¹•…È…Ñ¥Ù”µÁ½İ•È½…¹±”Í½±Ù”¸…ÍĞ½µÁ…É¥Í½¸½¹±äìÙ½±Ñ…”µ…¹¥ÑÕ‘”°5YÈ°É•Í¥ÍÑ…¹”°…¹±½ÍÍ•Ì…É”½µ¥ÑÑ•¸ˆ(€€€€€€€€€€€€¤°(€€€€€€€ô(€€€€€€€Í•±˜¹µ•Ñ¡½‘}•áÁ±…¹…Ñ¥½¸¹Í•ÑQ•áĞ¡µ•Ñ¡½‘}¹½Ñ•Ímµ•Ñ¡½‘t¤(€€€€€€€Í•±˜¹ÍÑ…ÑÕÍ	…È ¤¹Í¡½İ5•ÍÍ…”¡µ•Ñ¡½‘}¹½Ñ•Ímµ•Ñ¡½‘t°€ØÀÀÀ¤((€€€‘•˜}Í•±•Ñ•‘}Á½İ•É}™±½İ}µ•Ñ¡½¡Í•±˜¤€´øA½İ•É±½İ5•Ñ¡½è(€€€€€€€€ˆˆ‰9½Éµ…±¥é”EĞÌÍÑ½É•¥Ñ•´‘…Ñ„‰…¬Ñ¼Ñ¡”‘½µ…¥¸•¹Õ´¸ˆˆˆ((€€€€€€€Ù…±Õ”€ôÍ•±˜¹µ•Ñ¡½‘}¥¹ÁÕĞ¹ÕÉÉ•¹Ñ…Ñ„ ¤(€€€€€€€É•ÑÕÉ¸Ù…±Õ”¥˜¥Í¥¹ÍÑ…¹”¡Ù…±Õ”°A½İ•É±½İ5•Ñ¡½¤•±Í”A½İ•É±½İ5•Ñ¡½¡ÍÑÈ¡Ù…±Õ”¤¤((€€€‘•˜}É•™É•Í¡}É…Á¡}±•…É¹¥¹}Ù¥•Ü¡Í•±˜¤€´ø9½¹”è(€€€€€€€€ˆˆ‰-••ÀÉ…Á ™•…ÑÕÉ•ÌÍå¹¡É½¹¥é•İ¥Ñ Ñ¡”•‘¥Ñ…‰±”µ½‘•°…¹É•ÍÕ±Ğ¸ˆˆˆ((€€€€€€€¥˜¡…Í…ÑÑÈ¡Í•±˜°€‰É…Á¡}±•…É¹¥¹}Ù¥•Üˆ¤è(€€€€€€€€€€€Í•±˜¹É…Á¡}±•…É¹¥¹}Ù¥•Ü¹Í•Ñ!Ñµ° (€€€€€€€€€€€€€€€É…Á¡}±•…É¹¥¹}•áÁ±…¹…Ñ¥½¸¡Í•±˜¹ÁÉ½©•Ğ°Í•±˜¹±…ÍÑ}É•ÍÕ±Ğ¤(€€€€€€€€€€€€¤((€€€ÍÑ…Ñ¥µ•Ñ¡½(€€€‘•˜}•ÅÕ¥Áµ•¹Ñ}½µÁ½¹•¹Ñ}ÑåÁ”¡•ÅÕ¥Áµ•¹Ğ¤€´øÍÑÈè(€€€€€€€±…ÍÍ}¹…µ”€ôÑåÁ”¡•ÅÕ¥Áµ•¹Ğ¤¹}}¹…µ•}|(€€€€€€€¥˜±…ÍÍ}¹…µ”€ôô€‰áÑ•É¹…±É¥ˆè(€€€€€€€€€€€É•ÑÕÉ¸€‰áÑ•É¹…±É¥ˆ(€€€€€€€¥˜±…ÍÍ}¹…µ”€ôô€‰M¡Õ¹Ğˆè(€€€€€€€€€€€É•ÑÕÉ¸€ (€€€€€€€€€€€€€€€€‰…Á…¥Ñ½Èˆ(€€€€€€€€€€€€€€€¥˜•ÅÕ¥Áµ•¹Ğ¹­¥¹¥ÌM¡Õ¹Ñ-¥¹¹A%Q=H(€€€€€€€€€€€€€€€•±Í”€‰I•…Ñ½Èˆ(€€€€€€€€€€€€¤(€€€€€€€¥˜±…ÍÍ}¹…µ”€ôô€‰Mİ¥Ñ ˆè(€€€€€€€€€€€É•ÑÕÉ¸€ (€€€€€€€€€€€€€€€€‰	É•…­•Èˆ(€€€€€€€€€€€€€€€¥˜•ÅÕ¥Áµ•¹Ğ¹­¥¹¥ÌMİ¥Ñ¡-¥¹¹	I-H(€€€€€€€€€€€€€€€•±Í”€‰¥Í½¹¹•Ğˆ(€€€€€€€€€€€€¤(€€€€€€€É•ÑÕÉ¸ì(€€€€€€€€€€€€‰	ÕÌˆè€‰	ÕÌˆ°(€€€€€€€€€€€€‰•¹•É…Ñ½Èˆè€‰•¹•É…Ñ½Èˆ°(€€€€€€€€€€€€‰1¥¹”ˆè€‰1¥¹”ˆ°(€€€€€€€€€€€€‰QÉ…¹Í™½Éµ•Èˆè€‰QÉ…¹Í™½Éµ•Èˆ°(€€€€€€€€€€€€‰1½…ˆè€‰1½…ˆ°(€€€€€€€ô¹•Ğ¡±…ÍÍ}¹…µ”°€‰U¹­¹½İ¸ˆ¤((€€€‘•˜}ÕÁ‘…Ñ•}Ñ¥Ñ±”¡Í•±˜¤€´ø9½¹”è(€€€€€€€µ…É­•È€ô€ˆ€¨ˆ¥˜Í•±˜¹‘¥ÉÑä•±Í”€ˆˆ(€€€€€€€Í•±˜¹Í•Ñ]¥¹‘½İQ¥Ñ±”¡˜‰íÍ•±˜¹ÁÉ½©•Ğ¹¹…µ•õíµ…É­•ÉôƒŠPíAA1%Q%=9}95ôˆ¤(€€€€€€€Á…Ñ¡}Ñ•áĞ€ôÍÑÈ¡Í•±˜¹ÕÉÉ•¹Ñ}Á…Ñ ¤¥˜Í•±˜¹ÕÉÉ•¹Ñ}Á…Ñ •±Í”€‰9½ĞÍ…Ù•ˆ(€€€€€€€Í•±˜¹ÁÉ½©•Ñ}ÍÑ…ÑÕÌ¹Í•ÑQ•áĞ¡˜‰AÉ½©•ĞèíÍ•±˜¹ÁÉ½©•Ğ¹¹…µ•ô€ğ€íÁ…Ñ¡}Ñ•áÑô€ğ€í±•¸¡Í•±˜¹ÁÉ½©•Ğ¹‰ÕÍ•Ì¥ô¼Ğ‰ÕÍ•Ìˆ¤((€€€‘•˜}ÕÁ‘…Ñ•}Õ¹‘½}…Ñ¥½¹Ì¡Í•±˜¤€´ø9½¹”è(€€€€€€€Í•±˜¹Õ¹‘½}…Ñ¥½¸¹Í•Ñ¹…‰±•¡‰½½°¡Í•±˜¹Õ¹‘½}ÍÑ…¬¤¤(€€€€€€€Í•±˜¹É•‘½}…Ñ¥½¸¹Í•Ñ¹…‰±•¡‰½½°¡Í•±˜¹É•‘½}ÍÑ…¬¤¤((€€€‘•˜Í¡½İ}å‰ÕÌ¡Í•±˜¤€´ø9½¹”è(€€€€€€€¥˜¹½ĞÍ•±˜¹±…ÍÑ}É•ÍÕ±Ğ½È¹½ĞÍ•±˜¹±…ÍÑ}É•ÍÕ±Ğ¹å‰ÕÌè(€€€€€€€€€€€E5•ÍÍ…•	½à¹¥¹™½Éµ…Ñ¥½¸¡Í•±˜°€‰dµ‰ÕÌ5…ÑÉ¥àˆ°€‰IÕ¸„Ù…±¥Á½İ•È™±½Ü™¥ÉÍĞ¸ˆ¤(€€€€€€€€€€€É•ÑÕÉ¸(€€€€€€€¡•…‘•ÉÌ€ôm‰ÕÌ¹¹…µ”™½È‰ÕÌ¥¸Í•±˜¹ÁÉ½©•Ğ¹‰ÕÍ•Ì¥˜‰ÕÌ¹¥¹}Í•ÉÙ¥•t(€€€€€€€‘¥…±½œ€ôE¥…±½œ¡Í•±˜¤(€€€€€€€‘¥…±½œ¹Í•Ñ]¥¹‘½İQ¥Ñ±” ‰	ÕÌ‘µ¥ÑÑ…¹”5…ÑÉ¥à€¡ÁÔ¤ˆ¤(€€€€€€€‘¥…±½œ¹É•Í¥é” àÔÀ°€ÌÔÀ¤(€€€€€€€±…å½ÕĞ€ôEY	½á1…å½ÕĞ¡‘¥…±½œ¤(€€€€€€€±…‰•°€ôE1…‰•° (€€€€€€€€€€€€‰Q¡”½µÁ±•à¹•Ñİ½É¬µ…ÑÉ¥à‰•¡¥¹Ñ¡¥ÌÑ½Á½±½ä¸… •±°¥Ì€¬©¥¸Á•ÈÕ¹¥Ğ½¸Ñ¡”ÁÉ½©•ĞÍåÍÑ•´5Y‰…Í”¸ˆ(€€€€€€€€¤(€€€€€€€±…å½ÕĞ¹…‘‘]¥‘•Ğ¡±…‰•°¤(€€€€€€€Ñ…‰±”€ôEQ…‰±•]¥‘•Ğ¡±•¸¡¡•…‘•ÉÌ¤°±•¸¡¡•…‘•ÉÌ¤¤(€€€€€€€Ñ…‰±”¹Í•Ñ!½É¥é½¹Ñ…±!•…‘•É1…‰•±Ì¡¡•…‘•ÉÌ¤(€€€€€€€Ñ…‰±”¹Í•ÑY•ÉÑ¥…±!•…‘•É1…‰•±Ì¡¡•…‘•ÉÌ¤(€€€€€€€™½ÈÉ½Ü°Ù…±Õ•Ì¥¸•¹Õµ•É…Ñ”¡Í•±˜¹±…ÍÑ}É•ÍÕ±Ğ¹å‰ÕÌ¤è(€€€€€€€€€€€™½È½±Õµ¸°Ù…±Õ”¥¸•¹Õµ•É…Ñ”¡Ù…±Õ•Ì¤è(€€€€€€€€€€€€€€€Ñ…‰±”¹Í•Ñ%Ñ•´¡É½Ü°½±Õµ¸°EQ…‰±•]¥‘•Ñ%Ñ•´¡˜‰íÙ…±Õ”¹É•…°è¬¸Ù™ôíÙ…±Õ”¹¥µ…œè¬¸Ù™õ¨ˆ¤¤(€€€€€€€Ñ…‰±”¹É•Í¥é•½±Õµ¹ÍQ½½¹Ñ•¹ÑÌ ¤(€€€€€€€±…å½ÕĞ¹…‘‘]¥‘•Ğ¡Ñ…‰±”¤(€€€€€€€‘¥…±½œ¹•á•Œ ¤((€€€‘•˜•áÁ±…¥¹}ÍÑÕ‘ä¡Í•±˜¤€´ø9½¹”è(€€€€€€€‘¥…±½œ€ôE¥…±½œ¡Í•±˜¤(€€€€€€€µ•Ñ¡½€ô€ (€€€€€€€€€€€A½İ•É±½İ5•Ñ¡½¡Í•±˜¹±…ÍÑ}É•ÍÕ±Ğ¹µ•Ñ¡½¤(€€€€€€€€€€€¥˜Í•±˜¹±…ÍÑ}É•ÍÕ±Ğ(€€€€€€€€€€€•±Í”Í•±˜¹}Í•±•Ñ•‘}Á½İ•É}™±½İ}µ•Ñ¡½ ¤(€€€€€€€€¤(€€€€€€€‘¥…±½œ¹Í•Ñ]¥¹‘½İQ¥Ñ±”¡˜‰áÁ±…¥¸Q¡¥ÌMÑÕ‘äƒŠPíµ•Ñ¡½¹Ù…±Õ•ôˆ¤(€€€€€€€‘¥…±½œ¹É•Í¥é” ÜØÀ°€ØÔÀ¤(€€€€€€€±…å½ÕĞ€ôEY	½á1…å½ÕĞ¡‘¥…±½œ¤(€€€€€€€‰É½İÍ•È€ôEQ•áÑ	É½İÍ•È ¤(€€€€€€€¥˜Í•±˜¹±…ÍÑ}É•ÍÕ±Ğè(€€€€€€€€€€€‰É½İÍ•È¹Í•Ñ!Ñµ°¡•áÁ±…¥¹}±½…‘}™±½Ü¡Í•±˜¹ÁÉ½©•Ğ°Í•±˜¹±…ÍÑ}É•ÍÕ±Ğ¤¹¡Ñµ°¤(€€€€€€€•±Í”è(€€€€€€€€€€€•áÁ±…¹…Ñ¥½¹Ì€ôì(€€€€€€€€€€€€€€€A½İ•É±½İ5•Ñ¡½¹9]Q=9}IA!M=8è€ (€€€€€€€€€€€€€€€€€€€€ˆñ Èù9•İÑ½»ŠMI…Á¡Í½¸1½…±½Üğ½ Èøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆùAÉ½‰±•´èğ½ˆø™¥¹Ù½±Ñ…”µ…¹¥ÑÕ‘•Ì…¹…¹±•ÌÑ¡…Ğ‰…±…¹”É•…°…¹É•…Ñ¥Ù”Á½İ•È¸ğ½Àøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆù5•Ñ¡½èğ½ˆø…±Õ±…Ñ”L€ô[
İ½¹¨¡eX¤°™½É´ƒ:Q@¿:QDµ¥Íµ…Ñ¡•Ì°…ÍÍ•µ‰±”Ñ¡”…¹…±åÑ¥…°)…½‰¥…¸°€ˆ(€€€€€€€€€€€€€€€€€€€€‰…¹É•Á•…Ñ•‘±äÍ½±Ù”+:Qà€ôƒ:QL¸AX‰ÕÌ¡½±‘ÌÙ½±Ñ…”Õ¹Ñ¥°•¹•É…Ñ½È5YÈÉ•…¡•Ì„±¥µ¥Ğ¸ğ½Àøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆù	•ÍĞ™½Èèğ½ˆøÑ¡”½µÁ±•Ñ”ÍÑ•…‘äµÍÑ…Ñ”Á¥ÑÕÉ”èÙ½±Ñ…”°5YÈ°±½ÍÍ•Ì°±½…‘¥¹œ°…¹±¥µ¥ÑÌ¸ğ½Àøˆ(€€€€€€€€€€€€€€€€¤°(€€€€€€€€€€€€€€€A½İ•É±½İ5•Ñ¡½¹UMM}M%0è€ (€€€€€€€€€€€€€€€€€€€€ˆñ Èù…ÕÍÏŠMM•¥‘•°1½…±½Üğ½ Èøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆùAÉ½‰±•´èğ½ˆøÍ½±Ù”Ñ¡”Í…µ”¹½¹±¥¹•…ÈÁ½İ•È‰…±…¹”…Ì9•İÑ½»ŠMI…Á¡Í½¸¸ğ½Àøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆù5•Ñ¡½èğ½ˆøÙ¥Í¥Ğ•… ¹½¸µÉ•™•É•¹”‰ÕÌ¥¸ÑÕÉ¸…¹¥µµ•‘¥…Ñ•±äÕÍ”¥ÑÌ¹•İ•ÍĞÙ½±Ñ…”¥¸Ñ¡”¹•áĞÕÁ‘…Ñ”¸€ˆ(€€€€€€€€€€€€€€€€€€€€‰Q¡”Íİ••À¡¥ÍÑ½ÉäÍ¡½İÌµ¥Íµ…Ñ Í•ÑÑ±¥¹œ°ÕÍÕ…±±äµ½É”Í±½İ±äÑ¡…¸9•İÑ½¸¸ğ½Àøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆù	•ÍĞ™½Èèğ½ˆø±•…É¹¥¹œ¡½Ü¹•¥¡‰½É¥¹œÙ½±Ñ…”•ÍÑ¥µ…Ñ•Ì¥¹™±Õ•¹”½¹”…¹½Ñ¡•È¸ğ½Àøˆ(€€€€€€€€€€€€€€€€¤°(€€€€€€€€€€€€€€€A½İ•É±½İ5•Ñ¡½¹}A=]I}1=\è€ (€€€€€€€€€€€€€€€€€€€€ˆñ ÈùA½İ•È±½Üğ½ Èøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆùAÉ½‰±•´èğ½ˆø•ÍÑ¥µ…Ñ”…Ñ¥Ù”µÁ½İ•ÈÉ½ÕÑ¥¹œ…¹Ù½±Ñ…”…¹±•ÌÅÕ¥­±ä¸ğ½Àøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆù5•Ñ¡½èğ½ˆøÍ½±Ù”Ñ¡”±¥¹•…È•ÅÕ…Ñ¥½¸:à€ô@½¹”ÕÍ¥¹œ‰É…¹ É•…Ñ…¹•Ì¸ğ½Àøˆ(€€€€€€€€€€€€€€€€€€€€ˆñÀøñˆùÍÍÕµÁÑ¥½¹Ìèğ½ˆøñYğ¥Ì™¥á•…Ğ€Ä¸ÀÁÔìÉ•…Ñ¥Ù”Á½İ•È°É•Í¥ÍÑ…¹”°¡…É¥¹œ°…¹±½ÍÍ•Ì…É”½µ¥ÑÑ•¸€ˆ(€€€€€€€€€€€€€€€€€€€€‰Q¡½Í”é•É¼½È€Ä¸À½ÕÑÁÕÑÌ…É”…ÍÍÕµÁÑ¥½¹Ì°¹½ĞÁ¡åÍ¥…°É•ÍÕ±ÑÌ¸ğ½Àøˆ(€€€€€€€€€€€€€€€€¤°(€€€€€€€€€€€ô(€€€€€€€€€€€‰É½İÍ•È¹Í•Ñ!Ñµ° (€€€€€€€€€€€€€€€•áÁ±…¹…Ñ¥½¹Ímµ•Ñ¡½‘t(€€€€€€€€€€€€€€€€¬€ˆñÀøñˆù½µµ½¸‰±½­•Èèğ½ˆø…¸Õ¹Í½ÕÉ•¥Í±…¹½È¥¹Ù…±¥‰É…¹ ‘…Ñ„¸Y…±¥‘…Ñ”™¥ÉÍĞ…¹É•…Ñ¡”…±Õ±…Ñ¥½¸±½œ¸ğ½Àøˆ(€€€€€€€€€€€€¤(€€€€€€€±…å½ÕĞ¹…‘‘]¥‘•Ğ¡‰É½İÍ•È¤(€€€€€€€±½Í”€ôEAÕÍ¡	ÕÑÑ½¸ ‰±½Í”ˆ¤(€€€€€€€±½Í”¹±¥­•¹½¹¹•Ğ¡‘¥…±½œ¹…•ÁĞ¤(€€€€€€€±…å½ÕĞ¹…‘‘]¥‘•Ğ¡±½Í”¤(€€€€€€€‘¥…±½œ¹•á•Œ ¤((€€€‘•˜}Í¡½İ}Á•É}Õ¹¥Ñ}¡•±À¡Í•±˜¤€´ø9½¹”è(€€€€€€€E5•ÍÍ…•	½à¹¥¹™½Éµ…Ñ¥½¸ (€€€€€€€€€€€Í•±˜°(€€€€€€€€€€€€‰A•ÈµÕ¹¥Ğ…±Õ±…Ñ½Èˆ°(€€€€€€€€€€€€‰Q¡”¥¹Ñ•É…Ñ¥Ù”…±Õ±…Ñ½È¥ÌÍ¡•‘Õ±•™½ÈA¡…Í”€Ğ¸ÕÉÉ•¹Ğ½¹Ù•ÉÍ¥½¹ÌÕÍ”éq¹q¸ˆ(€€€€€€€€€€€€‰i‰…Í”€¡½¡´¤€ô­Y}13
È€¼5Y|Ï>q¸ˆ(€€€€€€€€€€€€‰%‰…Í”€¡¤€ô5Yƒ\€ÄÀÀÀ€¼€£Š"hÌƒ\­Y}10¥q¸ˆ(€€€€€€€€€€€€‰iÁÔ€ôi½¡´€¼i‰…Í•q¹q¸ˆ(€€€€€€€€€€€€‰1¥¹•Ì…¸…±É•…‘ä‰”Íİ¥Ñ¡•‰•Ñİ••¸ÁÔ…¹½¡´¥¸Ñ¡•¥ÈÁÉ½Á•ÉÑ¥•Ì¸ˆ°(€€€€€€€€¤((€€€‘•˜Í¡½İ}…‰½ÕĞ¡Í•±˜¤€´ø9½¹”è(€€€€€€€E5•ÍÍ…•	½à¹…‰½ÕĞ (€€€€€€€€€€€Í•±˜°(€€€€€€€€€€€˜‰‰½ÕĞíAA1%Q%=9}95ôˆ°(€€€€€€€€€€€˜ˆñˆùíAA1%Q%=9}95ôíAA1%Q%=9}YIM%=9ôğ½ˆøñ‰Èøñ‰Èøˆ(€€€€€€€€€€€€‰¸•‘Õ…Ñ¥½¹…°°¥¹ÍÁ•Ñ…‰±”Á½İ•ÈµÍåÍÑ•´µ½‘•±¥¹œ…ÁÁ±¥…Ñ¥½¸¥¹Ñ•¹Ñ¥½¹…±±ä±¥µ¥Ñ•Ñ¼™½ÕÈ‰ÕÍ•Ì¸ñ‰Èøñ‰Èøˆ(€€€€€€€€€€€€‰%Ğ¥¹±Õ‘•Ì…ÑÕ…°9•İÑ½»ŠMI…Á¡Í½¸°…ÕÍÏŠMM•¥‘•°°…¹•ÅÕ…Ñ¥½¹Ìì¥Ğ‘½•Ì¹½ĞÕÍ”µ½­•ÍÑÕ‘äÉ•ÍÕ±ÑÌ¸ˆ°(€€€€€€€€¤((€€€‘•˜}Í¡½İ}ÍÑ…ÑÕÍ}µ•ÍÍ…”¡Í•±˜°µ•ÍÍ…”èÍÑÈ¤€´ø9½¹”è(€€€€€€€Í•±˜¹ÍÑ…ÑÕÍ	…È ¤¹Í¡½İ5•ÍÍ…”¡µ•ÍÍ…”°€àÀÀÀ¤(€€€€€€€¥˜µ•ÍÍ…”¹ÍÑ…ÉÑÍİ¥Ñ  ‰M•±•Ğˆ¤½È€‰…Ğµ½ÍĞˆ¥¸µ•ÍÍ…”è(€€€€€€€€€€€E5•ÍÍ…•	½à¹¥¹™½Éµ…Ñ¥½¸¡Í•±˜°€‰5½‘•±¥¹œÕ¥‘…¹”ˆ°µ•ÍÍ…”¤((€€€‘•˜}…ÕÑ½Í…Ù”¡Í•±˜¤€´ø9½¹”è(€€€€€€€¥˜¹½ĞÍ•±˜¹‘¥ÉÑäè(€€€€€€€€€€€É•ÑÕÉ¸(€€€€€€€ÑÉäè(€€€€€€€€€€€‘¥É•Ñ½Éä€ôÕÍ•É}‘…Ñ…}‘¥É•Ñ½Éä ¤€¼€‰ÕÑ½Í…Ù”ˆ(€€€€€€€€€€€AÉ½©•ÑM•É¥…±¥é•È¹Í…Ù”¡Í•±˜¹ÁÉ½©•Ğ°‘¥É•Ñ½Éä€¼€‰É•½Ù•Éä¹ÁÍÍÑÕ‘¥¼¹©Í½¸ˆ¤(€€€€€€€€€€€Í•±˜¹ÍÑ…ÑÕÍ	…È ¤¹Í¡½İ5•ÍÍ…” ‰I•½Ù•Éä½ÁäÕÁ‘…Ñ•¸ˆ°€ÈÔÀÀ¤(€€€€€€€•á•ÁĞ=MÉÉ½Èè(€€€€€€€€€€€Í•±˜¹ÍÑ…ÑÕÍ	…È ¤¹Í¡½İ5•ÍÍ…” ‰½Õ±¹½ĞÕÁ‘…Ñ”Ñ¡”É•½Ù•Éä½Áä¸ˆ°€ĞÀÀÀ¤((€€€‘•˜}½¹™¥Éµ}‘¥Í…É¡Í•±˜¤€´ø‰½½°è(€€€€€€€¥˜¹½ĞÍ•±˜¹‘¥ÉÑäè(€€€€€€€€€€€É•ÑÕÉ¸QÉÕ”(€€€€€€€…¹Íİ•È€ôE5•ÍÍ…•	½à¹ÅÕ•ÍÑ¥½¸ (€€€€€€€€€€€Í•±˜°(€€€€€€€€€€€€‰U¹Í…Ù•¡…¹•Ìˆ°(€€€€€€€€€€€€‰M…Ù”¡…¹•ÌÑ¼Ñ¡”ÕÉÉ•¹ĞÁÉ½©•Ğ™¥ÉÍĞüˆ°(€€€€€€€€€€€E5•ÍÍ…•	½à¹MÑ…¹‘…É‘	ÕÑÑ½¸¹M…Ù”(€€€€€€€€€€€ğE5•ÍÍ…•	½à¹MÑ…¹‘…É‘	ÕÑÑ½¸¹¥Í…É(€€€€€€€€€€€ğE5•ÍÍ…•	½à¹MÑ…¹‘…É‘	ÕÑÑ½¸¹…¹•°°(€€€€€€€€¤(€€€€€€€¥˜…¹Íİ•È¥ÌE5•ÍÍ…•	½à¹MÑ…¹‘…É‘	ÕÑÑ½¸¹…¹•°è(€€€€€€€€€€€É•ÑÕÉ¸…±Í”(€€€€€€€¥˜…¹Íİ•È¥ÌE5•ÍÍ…•	½à¹MÑ…¹‘…É‘	ÕÑÑ½¸¹M…Ù”è(€€€€€€€€€€€É•ÑÕÉ¸Í•±˜¹Í…Ù•}ÁÉ½©•Ğ ¤(€€€€€€€É•ÑÕÉ¸QÉÕ”((€€€‘•˜±½Í•Ù•¹Ğ¡Í•±˜°•Ù•¹Ğ¤è€€Œ¹½Å„è8àÀÈ€´EĞ½Ù•ÉÉ¥‘”(€€€€€€€¥˜Í•±˜¹}İ½É­•É}Ñ¡É•…½ÈÍ•±˜¹¹¹}±…ˆ¹¥Í}‰ÕÍä ¤è(€€€€€€€€€€€E5•ÍÍ…•	½à¹¥¹™½Éµ…Ñ¥½¸¡Í•±˜°€‰MÑÕ‘äÉÕ¹¹¥¹œˆ°€‰…¹•°½Èİ…¥Ğ™½ÈÑ¡”…Ñ¥Ù”ÍÑÕ‘ä‰•™½É”±½Í¥¹œ¸ˆ¤(€€€€€€€€€€€•Ù•¹Ğ¹¥¹½É” ¤(€€€€€€€€€€€É•ÑÕÉ¸(€€€€€€€¥˜Í•±˜¹}½¹™¥Éµ}‘¥Í…É ¤è(€€€€€€€€€€€•Ù•¹Ğ¹…•ÁĞ ¤(€€€€€€€•±Í”è(€€€€€€€€€€€•Ù•¹Ğ¹¥¹½É” ¤(