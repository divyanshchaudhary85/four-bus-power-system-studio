"""Interactive engineering one-line diagram using Qt Graphics View."""

from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QByteArray, QMimeData, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsPixmapItem,
    QGraphicsPolygonItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QListView,
)

from power_system_studio.domain.enums import BusType, ShuntKind, SwitchKind
from power_system_studio.domain.equipment import (
    Bus,
    ExternalGrid,
    Generator,
    Line,
    Load,
    Shunt,
    Switch,
    Transformer,
)
from power_system_studio.domain.project import DiagramPosition, NetworkProject
from power_system_studio.domain.results import LoadFlowResult
from power_system_studio.ui.educational_content import component_lesson
from power_system_studio.ui.resources import component_icon
from power_system_studio.ui.theme import Theme, current_theme

COMPONENT_MIME = "application/x-four-bus-component"


class ComponentPalette(QListWidget):
    """Drag source for modeled one-line components."""

    COMPONENTS = (
        ("Bus", "Bus"),
        ("External Grid", "ExternalGrid"),
        ("Synchronous Generator", "Generator"),
        ("Transmission Line", "Line"),
        ("Transformer", "Transformer"),
        ("Load", "Load"),
        ("Shunt Capacitor", "Capacitor"),
        ("Shunt Reactor", "Reactor"),
        ("Circuit Breaker", "Breaker"),
        ("Disconnect Switch", "Disconnect"),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setAlternatingRowColors(True)
        self.setMouseTracking(True)
        self.setIconSize(QSize(42, 42))
        self.setObjectName("componentPalette")
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setWrapping(True)
        self.setWordWrap(True)
        self.setGridSize(QSize(118, 88))
        self.setSpacing(2)
        self.setToolTip(
            "Drag buses to empty canvas space. Drop bus-connected equipment near a bus. "
            "Select two buses before dropping a line or transformer."
        )
        for label, component_type in self.COMPONENTS:
            lesson = component_lesson(component_type)
            item = QListWidgetItem(component_icon(component_type, 48), label)
            item.setData(Qt.ItemDataRole.UserRole, component_type)
            item.setToolTip(
                f"{lesson.title}\n\nWhy it exists: {lesson.role}\n\n"
                f"Effect on the grid: {lesson.grid_effect}\n\n"
                f"How to place it: {lesson.drop_instruction}"
            )
            self.addItem(item)
        if self.count():
            self.setCurrentRow(0)

    def startDrag(self, supported_actions):  # noqa: N802 - Qt override
        item = self.currentItem()
        if not item:
            return
        mime = QMimeData()
        mime.setData(
            COMPONENT_MIME,
            QByteArray(str(item.data(Qt.ItemDataRole.UserRole)).encode("utf-8")),
        )
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.setPixmap(item.icon().pixmap(44, 44))
        drag.setHotSpot(item.icon().pixmap(44, 44).rect().center())
        drag.exec(Qt.DropAction.CopyAction)


class BusGraphicsItem(QGraphicsRectItem):
    """Movable bus symbol that persists snapped coordinates."""

    def __init__(
        self,
        bus: Bus,
        moved: Callable[[str, QPointF], None],
        result_text: str = "",
        abnormal: bool = False,
        dark_theme: bool = False,
    ):
        super().__init__(-55, -8, 110, 16)
        self.bus_id = bus.id
        self._moved = moved
        self.setData(0, bus.id)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setBrush(QColor("#c62828") if abnormal else QColor("#1769aa"))
        self.setPen(
            QPen(QColor("#cbd5e1") if dark_theme else QColor("#202124"), 1.5)
        )
        name = QGraphicsSimpleTextItem(bus.name, self)
        name.setBrush(QColor("#f8fafc") if dark_theme else QColor("#0f172a"))
        name.setPos(-55, -30)
        if result_text:
            result = QGraphicsSimpleTextItem(result_text, self)
            result.setBrush(
                QColor("#f87171")
                if abnormal and dark_theme
                else QColor("#c62828")
                if abnormal
                else QColor("#38bdf8")
                if dark_theme
                else QColor("#075985")
            )
            result.setPos(-55, 12)

    def itemChange(self, change, value):  # noqa: N802 - Qt override
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._moved(self.bus_id, value)
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, event):  # noqa: N802 - Qt override
        super().mouseReleaseEvent(event)
        grid = 20.0
        snapped = QPointF(
            round(self.pos().x() / grid) * grid,
            round(self.pos().y() / grid) * grid,
        )
        self.setPos(snapped)
        self._moved(self.bus_id, snapped)


class DiagramView(QGraphicsView):
    """Small-network one-line editor with drop, select, move, zoom, and results."""

    about_to_change = Signal()
    model_changed = Signal()
    equipment_selected = Signal(str)
    status_message = Signal(str)

    def __init__(self, project: NetworkProject, parent=None):
        super().__init__(parent)
        self.project = project
        self.scene_model = QGraphicsScene(self)
        self.setScene(self.scene_model)
        self.setAcceptDrops(True)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setSceneRect(QRectF(-1000, -750, 2000, 1500))
        self._result: LoadFlowResult | None = None
        self._refreshing = False
        self._theme = current_theme()
        self.drag_help = QLabel(self.viewport())
        self.drag_help.setObjectName("dragHelp")
        self.drag_help.setWordWrap(True)
        self.drag_help.setTextFormat(Qt.TextFormat.RichText)
        self.drag_help.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.drag_help.hide()
        self.scene_model.selectionChanged.connect(self._selection_changed)
        self.refresh()

    def set_project(self, project: NetworkProject) -> None:
        self.project = project
        self._result = None
        self.refresh()

    def set_results(self, result: LoadFlowResult | None) -> None:
        self._result = result
        self.refresh()

    def set_theme(self, theme: Theme) -> None:
        """Refresh scene colors after an application appearance change."""

        self._theme = theme
        self.refresh()
        self.viewport().update()

    def refresh(self) -> None:
        self._refreshing = True
        self.scene_model.clear()
        result_buses = {item.bus_id: item for item in (self._result.bus_results if self._result else [])}
        result_branches = {item.branch_id: item for item in (self._result.branch_results if self._result else [])}
        active_branch_ids = {branch.id for branch in self.project.active_branches()}
        bus_items: dict[str, BusGraphicsItem] = {}
        branch_midpoints: dict[str, QPointF] = {}
        for index, bus in enumerate(self.project.buses):
            bus_result = result_buses.get(bus.id)
            annotation = (
                f"{bus_result.voltage_pu:.4f} pu  {bus_result.angle_deg:+.2f}°"
                if bus_result
                else f"{bus.nominal_kv:g} kV  {bus.bus_type.value}"
            )
            item = BusGraphicsItem(
                bus,
                self._bus_moved,
                annotation,
                bool(bus_result and bus_result.voltage_violation),
                self._theme is Theme.DARK,
            )
            position = self.project.diagram_positions.get(
                bus.id, DiagramPosition((index % 2) * 280, (index // 2) * 220)
            )
            item.setPos(position.x, position.y)
            self.scene_model.addItem(item)
            bus_items[bus.id] = item

        for branch in [*self.project.lines, *self.project.transformers]:
            if branch.from_bus not in bus_items or branch.to_bus not in bus_items:
                continue
            from_position = bus_items[branch.from_bus].pos()
            to_position = bus_items[branch.to_bus].pos()
            branch_result = result_branches.get(branch.id)
            color = (
                QColor("#f87171")
                if branch_result and branch_result.overloaded and self._theme is Theme.DARK
                else QColor("#c62828")
                if branch_result and branch_result.overloaded
                else QColor("#94a3b8")
                if self._theme is Theme.DARK
                else QColor("#374151")
            )
            if branch.id not in active_branch_ids:
                color = QColor("#9ca3af")
            line = QGraphicsLineItem(
                from_position.x(), from_position.y(), to_position.x(), to_position.y()
            )
            line.setPen(QPen(color, 4 if isinstance(branch, Line) else 3, Qt.PenStyle.SolidLine))
            line.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
            line.setData(0, branch.id)
            line.setZValue(-2)
            self.scene_model.addItem(line)
            midpoint = (from_position + to_position) / 2
            label_text = branch.name
            if branch_result:
                label_text += f"\n{branch_result.from_p_mw:+.1f} MW / {branch_result.loading_percent:.1f}%"
            label = QGraphicsSimpleTextItem(label_text)
            label.setPos(midpoint.x() - 55, midpoint.y() + 24)
            label.setBrush(color)
            label.setData(0, branch.id)
            self.scene_model.addItem(label)

            branch_type = "Line" if isinstance(branch, Line) else "Transformer"
            branch_icon = QGraphicsPixmapItem(component_icon(branch_type, 38).pixmap(38, 38))
            branch_icon.setOffset(-19, -19)
            branch_icon.setPos(midpoint)
            branch_icon.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
            branch_icon.setData(0, branch.id)
            self.scene_model.addItem(branch_icon)
            branch_midpoints[branch.id] = midpoint

            if branch_result and abs(branch_result.from_p_mw) > 0.001:
                arrow = QGraphicsPolygonItem(
                    QPolygonF([QPointF(9, 0), QPointF(-7, -5), QPointF(-7, 5)])
                )
                arrow.setBrush(color)
                arrow.setPen(QPen(color, 1))
                dx = to_position.x() - from_position.x()
                dy = to_position.y() - from_position.y()
                angle = math.degrees(math.atan2(dy, dx))
                if branch_result.from_p_mw < 0:
                    angle += 180.0
                arrow.setRotation(angle)
                arrow.setPos(midpoint + QPointF(0, -22))
                arrow.setToolTip(
                    f"Solved real-power direction: {abs(branch_result.from_p_mw):.2f} MW"
                )
                self.scene_model.addItem(arrow)

        for group, default_component_type, color in (
            (self.project.external_grids, "ExternalGrid", "#7c3aed"),
            (self.project.generators, "Generator", "#047857"),
            (self.project.loads, "Load", "#b45309"),
            (self.project.shunts, "Capacitor", "#0369a1"),
        ):
            offsets: dict[str, int] = {}
            for equipment in group:
                if equipment.connected_bus not in bus_items:
                    continue
                bus_item = bus_items[equipment.connected_bus]
                slot = offsets.get(equipment.connected_bus, 0)
                offsets[equipment.connected_bus] = slot + 1
                point = bus_item.pos() + QPointF(-45 + slot * 60, 70)
                connector = QGraphicsLineItem(bus_item.pos().x(), bus_item.pos().y(), point.x(), point.y())
                connector.setPen(QPen(QColor(color), 2))
                connector.setZValue(-1)
                self.scene_model.addItem(connector)
                component_type = default_component_type
                if isinstance(equipment, Shunt):
                    component_type = (
                        "Capacitor"
                        if equipment.kind is ShuntKind.CAPACITOR
                        else "Reactor"
                    )
                icon = QGraphicsPixmapItem(component_icon(component_type, 48).pixmap(48, 48))
                icon.setOffset(-24, -24)
                icon.setPos(point)
                icon.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
                icon.setData(0, equipment.id)
                icon.setToolTip(component_lesson(component_type).grid_effect)
                self.scene_model.addItem(icon)
                caption = QGraphicsSimpleTextItem(equipment.name)
                caption.setBrush(
                    QColor("#e2e8f0")
                    if self._theme is Theme.DARK
                    else QColor("#0f172a")
                )
                caption.setPos(point.x() - 45, point.y() + 26)
                caption.setData(0, equipment.id)
                self.scene_model.addItem(caption)

        for switch in self.project.switches:
            midpoint = branch_midpoints.get(switch.controlled_equipment_id)
            if midpoint is None:
                continue
            component_type = (
                "Breaker" if switch.kind is SwitchKind.BREAKER else "Disconnect"
            )
            icon = QGraphicsPixmapItem(component_icon(component_type, 38).pixmap(38, 38))
            icon.setOffset(-19, -19)
            icon.setPos(midpoint + QPointF(0, -50))
            icon.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
            icon.setData(0, switch.id)
            icon.setOpacity(1.0 if switch.is_closed else 0.72)
            icon.setToolTip(
                f"{switch.name}: {'CLOSED — branch is electrically connected' if switch.is_closed else 'OPEN — branch is removed from Y-bus'}"
            )
            self.scene_model.addItem(icon)
            state = QGraphicsSimpleTextItem("CLOSED" if switch.is_closed else "OPEN")
            state.setBrush(QColor("#047857") if switch.is_closed else QColor("#b91c1c"))
            state.setPos(midpoint.x() - 23, midpoint.y() - 82)
            state.setData(0, switch.id)
            self.scene_model.addItem(state)
        self._refreshing = False

    def drawBackground(self, painter, rect):  # noqa: N802 - Qt override
        super().drawBackground(painter, rect)
        grid = 20
        painter.fillRect(
            rect,
            QColor("#0b1220") if self._theme is Theme.DARK else QColor("#ffffff"),
        )
        painter.setPen(
            QPen(
                QColor("#263449")
                if self._theme is Theme.DARK
                else QColor("#e5e7eb"),
                0,
            )
        )
        left = int(rect.left()) - int(rect.left()) % grid
        top = int(rect.top()) - int(rect.top()) % grid
        for x in range(left, int(rect.right()), grid):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
        for y in range(top, int(rect.bottom()), grid):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)

    def dragEnterEvent(self, event):  # noqa: N802 - Qt override
        if event.mimeData().hasFormat(COMPONENT_MIME):
            component_type = bytes(event.mimeData().data(COMPONENT_MIME)).decode("utf-8")
            point = self.mapToScene(event.position().toPoint())
            self._show_drag_help(component_type, point)
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):  # noqa: N802 - Qt override
        if event.mimeData().hasFormat(COMPONENT_MIME):
            component_type = bytes(event.mimeData().data(COMPONENT_MIME)).decode("utf-8")
            point = self.mapToScene(event.position().toPoint())
            self._show_drag_help(component_type, point)
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):  # noqa: N802 - Qt override
        if not event.mimeData().hasFormat(COMPONENT_MIME):
            super().dropEvent(event)
            return
        self.drag_help.hide()
        component_type = bytes(event.mimeData().data(COMPONENT_MIME)).decode("utf-8")
        point = self._snap(self.mapToScene(event.position().toPoint()))
        try:
            self.about_to_change.emit()
            changed = self._add_component(component_type, point)
        except ValueError as exc:
            self.status_message.emit(str(exc))
            changed = False
        if changed:
            self.project.touch()
            self.refresh()
            self.model_changed.emit()
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):  # noqa: N802 - Qt override
        self.drag_help.hide()
        super().dragLeaveEvent(event)

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if self.drag_help.isVisible():
            self.drag_help.setFixedWidth(max(320, min(590, self.viewport().width() - 40)))
            self.drag_help.adjustSize()

    def wheelEvent(self, event):  # noqa: N802 - Qt override
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)

    def mouseDoubleClickEvent(self, event):  # noqa: N802 - Qt override
        item = self.itemAt(event.position().toPoint())
        if item and item.data(0):
            self.equipment_selected.emit(str(item.data(0)))
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802 - Qt override
        moved_bus = any(
            isinstance(item, BusGraphicsItem) for item in self.scene_model.selectedItems()
        )
        super().mouseReleaseEvent(event)
        if moved_bus and event.button() is Qt.MouseButton.LeftButton:
            # Rebuild branch geometry after a bus move; electrical references are unchanged.
            self.project.touch()
            self.refresh()
            self.model_changed.emit()

    def delete_selected(self) -> None:
        ids = {str(item.data(0)) for item in self.scene_model.selectedItems() if item.data(0)}
        if not ids:
            return
        self.about_to_change.emit()
        removed_buses = {bus.id for bus in self.project.buses if bus.id in ids}
        self.project.buses[:] = [bus for bus in self.project.buses if bus.id not in ids]
        for attribute in (
            "external_grids", "generators", "loads", "shunts", "measurements"
        ):
            group = getattr(self.project, attribute)
            group[:] = [
                item
                for item in group
                if item.id not in ids and getattr(item, "connected_bus", "") not in removed_buses
            ]
        for attribute in ("lines", "transformers"):
            group = getattr(self.project, attribute)
            group[:] = [
                item
                for item in group
                if item.id not in ids
                and item.from_bus not in removed_buses
                and item.to_bus not in removed_buses
            ]
        self.project.switches[:] = [
            item
            for item in self.project.switches
            if item.id not in ids and item.controlled_equipment_id not in ids
        ]
        self.project.touch()
        self.refresh()
        self.model_changed.emit()

    def selected_equipment_ids(self) -> list[str]:
        return [str(item.data(0)) for item in self.scene_model.selectedItems() if item.data(0)]

    def _add_component(self, component_type: str, point: QPointF) -> bool:
        if component_type == "Bus":
            index = len(self.project.buses) + 1
            bus = Bus(name=f"Bus {index}")
            self.project.add_bus(bus)
            self.project.diagram_positions[bus.id] = DiagramPosition(point.x(), point.y())
            return True
        if component_type in {"Line", "Transformer"}:
            selected = [
                equipment_id
                for equipment_id in self.selected_equipment_ids()
                if self.project.bus_by_id(equipment_id)
            ]
            if len(selected) != 2:
                raise ValueError("Select exactly two buses, then drop the line or transformer onto the canvas.")
            if component_type == "Line":
                self.project.lines.append(
                    Line(name=f"Line {len(self.project.lines) + 1}", from_bus=selected[0], to_bus=selected[1])
                )
            else:
                first = self.project.bus_by_id(selected[0])
                second = self.project.bus_by_id(selected[1])
                self.project.transformers.append(
                    Transformer(
                        name=f"Transformer {len(self.project.transformers) + 1}",
                        from_bus=selected[0],
                        to_bus=selected[1],
                        primary_kv=first.nominal_kv if first else 230.0,
                        secondary_kv=second.nominal_kv if second else 115.0,
                    )
                )
            return True

        bus = self._nearest_bus(point)
        if not bus:
            raise ValueError("Add a bus first, then drop this component near the bus it should connect to.")
        if component_type == "ExternalGrid":
            bus.bus_type = BusType.SLACK
            self.project.external_grids.append(
                ExternalGrid(name=f"External Grid {len(self.project.external_grids) + 1}", connected_bus=bus.id)
            )
        elif component_type == "Generator":
            if bus.bus_type is not BusType.SLACK:
                bus.bus_type = BusType.PV
            self.project.generators.append(
                Generator(name=f"Generator {len(self.project.generators) + 1}", connected_bus=bus.id)
            )
        elif component_type == "Load":
            self.project.loads.append(
                Load(name=f"Load {len(self.project.loads) + 1}", connected_bus=bus.id, active_power_mw=25.0, reactive_power_mvar=10.0)
            )
        elif component_type in {"Capacitor", "Reactor"}:
            kind = ShuntKind.CAPACITOR if component_type == "Capacitor" else ShuntKind.REACTOR
            self.project.shunts.append(
                Shunt(
                    name=f"Shunt {kind.value} {len(self.project.shunts) + 1}",
                    connected_bus=bus.id,
                    kind=kind,
                    nominal_kv=bus.nominal_kv,
                )
            )
        elif component_type in {"Breaker", "Disconnect"}:
            branch_ids = [
                item_id
                for item_id in self.selected_equipment_ids()
                if isinstance(self.project.equipment_by_id(item_id), (Line, Transformer))
            ]
            if len(branch_ids) != 1:
                raise ValueError("Select one line or transformer before adding its breaker or disconnect switch.")
            kind = SwitchKind.BREAKER if component_type == "Breaker" else SwitchKind.DISCONNECT
            self.project.switches.append(
                Switch(
                    name=f"{kind.value} {len(self.project.switches) + 1}",
                    kind=kind,
                    controlled_equipment_id=branch_ids[0],
                )
            )
        else:
            self.status_message.emit(f"{component_type} will be introduced in a later study phase.")
            return False
        return True

    def _nearest_bus(self, point: QPointF) -> Bus | None:
        nearest: tuple[float, Bus] | None = None
        for bus in self.project.buses:
            position = self.project.diagram_positions.get(bus.id, DiagramPosition())
            distance = (QPointF(position.x, position.y) - point).manhattanLength()
            if nearest is None or distance < nearest[0]:
                nearest = (distance, bus)
        return nearest[1] if nearest else None

    def _show_drag_help(self, component_type: str, point: QPointF) -> None:
        lesson = component_lesson(component_type)
        context = ""
        if component_type == "Bus":
            context = "A new electrical node will be created at the highlighted drop location."
        elif component_type in {"Line", "Transformer"}:
            selected_buses = [
                self.project.bus_by_id(item_id)
                for item_id in self.selected_equipment_ids()
                if self.project.bus_by_id(item_id)
            ]
            if len(selected_buses) == 2:
                context = (
                    f"Ready to connect {selected_buses[0].name} and {selected_buses[1].name}."
                )
            else:
                context = f"Select two buses first; currently selected: {len(selected_buses)}."
        elif component_type in {"Breaker", "Disconnect"}:
            selected_branches = [
                item_id
                for item_id in self.selected_equipment_ids()
                if isinstance(self.project.equipment_by_id(item_id), (Line, Transformer))
            ]
            context = (
                f"Ready to control {self.project.equipment_by_id(selected_branches[0]).name}."
                if len(selected_branches) == 1
                else "Select exactly one line or transformer first."
            )
        else:
            nearest = self._nearest_bus(point)
            context = (
                f"If dropped here, it will connect to the nearest bus: {nearest.name}."
                if nearest
                else "Add a bus before placing bus-connected equipment."
            )
        self.drag_help.setText(
            lesson.drag_html()
            + f"<br><span style='color:#0f766e'><b>Right now:</b> {context}</span>"
        )
        self.drag_help.setFixedWidth(max(320, min(590, self.viewport().width() - 40)))
        self.drag_help.adjustSize()
        self.drag_help.move(20, 20)
        self.drag_help.show()
        self.drag_help.raise_()

    def _bus_moved(self, bus_id: str, point: QPointF) -> None:
        if self._refreshing:
            return
        snapped = self._snap(point)
        self.project.diagram_positions[bus_id] = DiagramPosition(snapped.x(), snapped.y())

    @staticmethod
    def _snap(point: QPointF) -> QPointF:
        grid = 20.0
        return QPointF(round(point.x() / grid) * grid, round(point.y() / grid) * grid)

    def _selection_changed(self) -> None:
        selected = self.scene_model.selectedItems()
        if selected and selected[0].data(0):
            self.equipment_selected.emit(str(selected[0].data(0)))
        elif not selected:
            self.equipment_selected.emit("")
