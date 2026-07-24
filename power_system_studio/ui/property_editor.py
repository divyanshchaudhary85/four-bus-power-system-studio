"""Generic, readable property editor for dataclass equipment models."""

from __future__ import annotations

from dataclasses import fields
from enum import Enum

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from power_system_studio.domain.equipment import Equipment
from power_system_studio.domain.project import NetworkProject
from power_system_studio.ui.parameter_help import (
    VOLTAGE_LEVELS_KV,
    parameter_definition,
)


class PropertyEditor(QWidget):
    """Edit the selected dataclass using type-aware table cells."""

    about_to_apply = Signal()
    applied = Signal(str)

    def __init__(self, project: NetworkProject, parent=None):
        super().__init__(parent)
        self.project = project
        self.equipment: Equipment | None = None
        layout = QVBoxLayout(self)
        self.heading = QLabel("No component selected")
        self.heading.setStyleSheet("font-weight: 600; font-size: 14px;")
        layout.addWidget(self.heading)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Parameter", "Value", "What it means"]
        )
        self.table.setWordWrap(True)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Interactive
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.table.setColumnWidth(1, 165)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, 1)
        self.parameter_detail = QLabel(
            "Select a parameter row to see its meaning here."
        )
        self.parameter_detail.setWordWrap(True)
        self.parameter_detail.setObjectName("hintText")
        self.parameter_detail.setMinimumHeight(46)
        layout.addWidget(self.parameter_detail)
        self.apply_button = QPushButton("Apply changes")
        self.apply_button.setEnabled(False)
        self.apply_button.clicked.connect(self.apply)
        layout.addWidget(self.apply_button)
        sign_note = QLabel(
            "Sign convention: generator and capacitor injections are positive; "
            "loads and reactor withdrawals are entered as positive nameplate values."
        )
        sign_note.setWordWrap(True)
        sign_note.setObjectName("hintText")
        layout.addWidget(sign_note)
        self.table.currentCellChanged.connect(self._show_parameter_detail)

    def set_project(self, project: NetworkProject) -> None:
        self.project = project
        self.show_equipment("")

    def show_equipment(self, equipment_id: str) -> None:
        self.equipment = self.project.equipment_by_id(equipment_id)
        self.table.setRowCount(0)
        self.apply_button.setEnabled(self.equipment is not None)
        if not self.equipment:
            self.heading.setText("No component selected")
            self.parameter_detail.setText(
                "Select a component, then select any parameter row to see its plain-language meaning."
            )
            return
        self.heading.setText(f"{type(self.equipment).__name__}: {self.equipment.name}")
        for model_field in fields(self.equipment):
            row = self.table.rowCount()
            self.table.insertRow(row)
            label = QTableWidgetItem(model_field.name.replace("_", " ").title())
            label.setData(Qt.ItemDataRole.UserRole, model_field.name)
            label.setFlags(label.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, label)
            value = getattr(self.equipment, model_field.name)
            definition = parameter_definition(self.equipment, model_field.name)
            help_cell = QTableWidgetItem(definition)
            help_cell.setFlags(help_cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            help_cell.setToolTip(definition)
            self.table.setItem(row, 2, help_cell)
            label.setToolTip(definition)
            if model_field.name == "id":
                cell = QTableWidgetItem(str(value))
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, 1, cell)
            elif model_field.name in {"connected_bus", "from_bus", "to_bus"}:
                combo = QComboBox()
                combo.addItem("— select bus —", "")
                for bus in self.project.buses:
                    combo.addItem(f"{bus.name} ({bus.nominal_kv:g} kV)", bus.id)
                index = combo.findData(value)
                combo.setCurrentIndex(max(0, index))
                self.table.setCellWidget(row, 1, combo)
            elif model_field.name == "controlled_equipment_id":
                combo = QComboBox()
                combo.addItem("— select branch —", "")
                for branch in [*self.project.lines, *self.project.transformers]:
                    combo.addItem(branch.name, branch.id)
                index = combo.findData(value)
                combo.setCurrentIndex(max(0, index))
                self.table.setCellWidget(row, 1, combo)
            elif isinstance(value, Enum):
                combo = QComboBox()
                for option in type(value):
                    combo.addItem(option.value, option.value)
                combo.setCurrentIndex(combo.findData(value.value))
                self.table.setCellWidget(row, 1, combo)
            elif isinstance(value, bool):
                combo = QComboBox()
                combo.addItem("True", True)
                combo.addItem("False", False)
                combo.setCurrentIndex(combo.findData(value))
                self.table.setCellWidget(row, 1, combo)
            elif model_field.name in {
                "nominal_kv",
                "primary_kv",
                "secondary_kv",
            }:
                combo = QComboBox()
                combo.setEditable(True)
                combo.setProperty("voltagePreset", True)
                for voltage_kv in VOLTAGE_LEVELS_KV:
                    combo.addItem(f"{voltage_kv:g} kV", voltage_kv)
                index = combo.findData(float(value))
                if index >= 0:
                    combo.setCurrentIndex(index)
                else:
                    combo.setEditText(str(value))
                combo.setToolTip(definition)
                self.table.setCellWidget(row, 1, combo)
            else:
                self.table.setItem(row, 1, QTableWidgetItem("" if value is None else str(value)))
        self.table.resizeRowsToContents()
        if self.table.rowCount():
            self.table.setCurrentCell(0, 0)

    def apply(self) -> None:
        if not self.equipment:
            return
        self.about_to_apply.emit()
        try:
            for row in range(self.table.rowCount()):
                field_name = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
                if field_name == "id":
                    continue
                existing = getattr(self.equipment, field_name)
                widget = self.table.cellWidget(row, 1)
                if isinstance(widget, QComboBox):
                    if widget.property("voltagePreset"):
                        # Parse displayed text even for an edited preset.  An
                        # editable combo can otherwise retain stale item data.
                        raw = widget.currentText().replace("kV", "").strip()
                    else:
                        raw = widget.currentData()
                else:
                    raw = self.table.item(row, 1).text().strip()
                setattr(self.equipment, field_name, self._coerce(raw, existing))
        except (TypeError, ValueError) as exc:
            self.heading.setText(f"Invalid value: {exc}")
            return
        self.project.touch()
        equipment_id = self.equipment.id
        self.show_equipment(equipment_id)
        self.applied.emit(equipment_id)

    def _show_parameter_detail(
        self,
        current_row: int,
        current_column: int,
        previous_row: int,
        previous_column: int,
    ) -> None:
        if current_row < 0 or not self.equipment:
            return
        label = self.table.item(current_row, 0)
        if label is None:
            return
        field_name = str(label.data(Qt.ItemDataRole.UserRole))
        self.parameter_detail.setText(
            f"{label.text()}: {parameter_definition(self.equipment, field_name)}"
        )

    @staticmethod
    def _coerce(raw, existing):
        if isinstance(existing, Enum):
            return type(existing)(raw)
        if isinstance(existing, bool):
            return bool(raw)
        if isinstance(existing, int):
            return int(raw)
        if isinstance(existing, float):
            return float(raw)
        if existing is None:
            return None if raw in ("", None) else float(raw)
        return str(raw)
