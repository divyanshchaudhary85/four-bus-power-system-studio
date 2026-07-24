"""Render the project SVG into a Windows ICO without external image tools."""

from __future__ import annotations

from pathlib import Path
import struct

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QRectF, QSize
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "app_icon.svg"
DESTINATION = ROOT / "assets" / "app_icon.ico"
PNG_DESTINATION = ROOT / "assets" / "app_icon.png"


def render_png(size: int = 256) -> bytes:
    """Render the source vector into a transparent PNG byte stream."""

    renderer = QSvgRenderer(str(SOURCE))
    if not renderer.isValid():
        raise RuntimeError(f"Could not read SVG icon: {SOURCE}")
    image = QImage(QSize(size, size), QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise RuntimeError("Qt could not encode the rendered application icon.")
    return bytes(data)


def make_ico(png: bytes, size: int = 256) -> bytes:
    """Wrap a PNG image in the standard single-image ICO container."""

    header = struct.pack("<HHH", 0, 1, 1)
    width = 0 if size == 256 else size
    height = 0 if size == 256 else size
    directory = struct.pack(
        "<BBBBHHII",
        width,
        height,
        0,
        0,
        1,
        32,
        len(png),
        6 + 16,
    )
    return header + directory + png


def main() -> None:
    png = render_png()
    PNG_DESTINATION.write_bytes(png)
    DESTINATION.write_bytes(make_ico(png))
    print(f"Created {DESTINATION}")


if __name__ == "__main__":
    main()
