"""Scalable engineering-style icons drawn with Qt primitives.

These symbols are original to this project and intentionally avoid proprietary
vendor artwork. Drawing them in code keeps palette and canvas icons crisp at
different Windows display scaling factors.
"""

from __future__ import annotations

import math
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)


COLORS = {
    "Bus": "#2563eb",
    "ExternalGrid": "#7c3aed",
    "Generator": "#059669",
    "Line": "#475569",
    "Transformer": "#0891b2",
    "Load": "#d97706",
    "Capacitor": "#0284c7",
    "Reactor": "#6366f1",
    "Breaker": "#dc2626",
    "Disconnect": "#be123c",
}


@lru_cache(maxsize=64)
def component_icon(component_type: str, size: int = 48) -> QIcon:
    """Return a crisp, transparent QIcon for a modeled component type."""

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scale = size / 48.0
    painter.scale(scale, scale)

    color = QColor(COLORS.get(component_type, "#475569"))
    pale = QColor(color)
    pale.setAlpha(28)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(pale))
    painter.drawRoundedRect(QRectF(1.5, 1.5, 45, 45), 9, 9)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(color, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))

    drawing = {
        "Bus": _draw_bus,
        "ExternalGrid": _draw_external_grid,
        "Generator": _draw_generator,
        "Line": _draw_line,
        "Transformer": _draw_transformer,
        "Load": _draw_load,
        "Capacitor": _draw_capacitor,
        "Reactor": _draw_reactor,
        "Breaker": _draw_breaker,
        "Disconnect": _draw_disconnect,
    }.get(component_type, _draw_unknown)
    drawing(painter, color)
    painter.end()
    return QIcon(pixmap)


def _draw_bus(painter: QPainter, color: QColor) -> None:
    painter.setPen(QPen(color, 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(9, 24), QPointF(39, 24))
    painter.setPen(QPen(color, 2.1))
    painter.drawLine(QPointF(16, 13), QPointF(16, 21))
    painter.drawLine(QPointF(32, 27), QPointF(32, 35))
    painter.drawEllipse(QPointF(16, 11), 2, 2)
    painter.drawEllipse(QPointF(32, 37), 2, 2)


def _draw_external_grid(painter: QPainter, color: QColor) -> None:
    painter.drawEllipse(QRectF(10, 8, 28, 28))
    painter.drawLine(QPointF(16, 15), QPointF(32, 15))
    painter.drawLine(QPointF(14, 22), QPointF(34, 22))
    painter.drawLine(QPointF(16, 29), QPointF(32, 29))
    painter.drawLine(QPointF(24, 36), QPointF(24, 41))
    painter.setPen(QPen(color, 1.5))
    painter.drawLine(QPointF(18, 41), QPointF(30, 41))


def _draw_generator(painter: QPainter, color: QColor) -> None:
    painter.drawEllipse(QRectF(8, 8, 32, 32))
    path = QPainterPath(QPointF(13, 24))
    for step in range(1, 23):
        x = 13 + step
        y = 24 - 5 * math.sin(step / 22 * 2 * math.pi)
        path.lineTo(x, y)
    painter.drawPath(path)
    painter.setFont(QFont("Segoe UI", 7, QFont.Weight.DemiBold))
    painter.drawText(QRectF(15, 29, 18, 8), Qt.AlignmentFlag.AlignCenter, "GEN")


def _draw_line(painter: QPainter, color: QColor) -> None:
    painter.drawEllipse(QPointF(8, 34), 2.4, 2.4)
    painter.drawEllipse(QPointF(40, 12), 2.4, 2.4)
    painter.setPen(QPen(color, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(10, 33), QPointF(38, 13))
    painter.setPen(QPen(color, 1.5))
    painter.drawLine(QPointF(17, 27), QPointF(19, 35))
    painter.drawLine(QPointF(29, 19), QPointF(31, 27))


def _draw_transformer(painter: QPainter, color: QColor) -> None:
    painter.drawLine(QPointF(7, 24), QPointF(14, 24))
    painter.drawEllipse(QRectF(12, 13, 21, 22))
    painter.drawEllipse(QRectF(22, 13, 21, 22))
    painter.drawLine(QPointF(43, 24), QPointF(46, 24))
    painter.setFont(QFont("Segoe UI", 7, QFont.Weight.DemiBold))
    painter.drawText(QRectF(14, 34, 20, 8), Qt.AlignmentFlag.AlignCenter, "TAP")


def _draw_load(painter: QPainter, color: QColor) -> None:
    painter.drawLine(QPointF(24, 7), QPointF(24, 24))
    painter.setBrush(QBrush(color))
    painter.drawPolygon(QPolygonF([QPointF(18, 20), QPointF(30, 20), QPointF(24, 29)]))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(11, 30, 26, 10), 3, 3)
    painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
    painter.drawText(QRectF(11, 30, 26, 10), Qt.AlignmentFlag.AlignCenter, "P + jQ")


def _draw_capacitor(painter: QPainter, color: QColor) -> None:
    painter.drawLine(QPointF(24, 7), QPointF(24, 19))
    painter.setPen(QPen(color, 3.2))
    painter.drawLine(QPointF(14, 20), QPointF(34, 20))
    painter.drawLine(QPointF(14, 27), QPointF(34, 27))
    painter.setPen(QPen(color, 2.1))
    painter.drawLine(QPointF(24, 28), QPointF(24, 36))
    painter.drawLine(QPointF(17, 36), QPointF(31, 36))
    painter.drawLine(QPointF(20, 40), QPointF(28, 40))


def _draw_reactor(painter: QPainter, color: QColor) -> None:
    painter.drawLine(QPointF(24, 6), QPointF(24, 12))
    path = QPainterPath(QPointF(24, 12))
    path.cubicTo(12, 14, 12, 20, 24, 22)
    path.cubicTo(36, 24, 36, 30, 24, 32)
    path.cubicTo(12, 34, 12, 40, 24, 41)
    painter.drawPath(path)
    painter.drawLine(QPointF(24, 41), QPointF(24, 44))


def _draw_breaker(painter: QPainter, color: QColor) -> None:
    painter.drawLine(QPointF(6, 24), QPointF(15, 24))
    painter.drawEllipse(QPointF(18, 24), 2.5, 2.5)
    painter.drawEllipse(QPointF(35, 24), 2.5, 2.5)
    painter.setPen(QPen(color, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(20, 22), QPointF(32, 14))
    painter.setPen(QPen(color, 2.1))
    painter.drawLine(QPointF(38, 24), QPointF(45, 24))
    painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
    painter.drawText(QRectF(13, 32, 24, 8), Qt.AlignmentFlag.AlignCenter, "CB")


def _draw_disconnect(painter: QPainter, color: QColor) -> None:
    painter.drawLine(QPointF(6, 24), QPointF(15, 24))
    painter.drawEllipse(QPointF(18, 24), 2.2, 2.2)
    painter.drawEllipse(QPointF(36, 24), 2.2, 2.2)
    painter.setPen(QPen(color, 2.2))
    painter.drawLine(QPointF(20, 22), QPointF(34, 10))
    painter.drawLine(QPointF(38, 24), QPointF(45, 24))
    painter.setFont(QFont("Segoe UI", 6, QFont.Weight.DemiBold))
    painter.drawText(QRectF(9, 33, 30, 8), Qt.AlignmentFlag.AlignCenter, "ISOLATE")


def _draw_unknown(painter: QPainter, color: QColor) -> None:
    painter.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
    painter.drawText(QRectF(4, 4, 40, 40), Qt.AlignmentFlag.AlignCenter, "?")
