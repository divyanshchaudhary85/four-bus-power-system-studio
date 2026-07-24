"""Persistent light and dark themes built from one modern token system.

Both themes share a single QSS template so spacing, radii, and hierarchy stay
identical; only the color tokens change. The sky accent marks physics actions
and the violet accent marks the machine-learning (GNN Lab) surface.
"""

from __future__ import annotations

from enum import Enum

from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


class Theme(str, Enum):
    LIGHT = "Light"
    DARK = "Dark"


LIGHT_TOKENS = {
    "window": "#f4f7fb",
    "surface": "#ffffff",
    "surface2": "#e9eef5",
    "border": "#d7dfea",
    "text": "#0f172a",
    "muted": "#5b6b7e",
    "accent": "#0284c7",
    "accent_strong": "#0369a1",
    "accent_soft": "#dff0fb",
    "violet": "#7c3aed",
    "violet_strong": "#6d28d9",
    "violet_soft": "#ede9fe",
    "danger": "#b91c1c",
    "selection_text": "#ffffff",
}

DARK_TOKENS = {
    "window": "#0b1220",
    "surface": "#111c30",
    "surface2": "#182740",
    "border": "#27395a",
    "text": "#e6edf6",
    "muted": "#8fa3ba",
    "accent": "#38bdf8",
    "accent_strong": "#0ea5e9",
    "accent_soft": "#123a5c",
    "violet": "#a78bfa",
    "violet_strong": "#8b5cf6",
    "violet_soft": "#312a5e",
    "danger": "#f87171",
    "selection_text": "#08121f",
}


def current_theme() -> Theme:
    """Return the saved user theme, falling back safely to Light."""

    value = QSettings().value("appearance/theme", Theme.LIGHT.value)
    try:
        return Theme(str(value))
    except ValueError:
        return Theme.LIGHT


def apply_theme(
    application: QApplication,
    theme: Theme,
    persist: bool = True,
) -> None:
    """Apply a complete application palette and stylesheet."""

    application.setStyle("Fusion")
    tokens = DARK_TOKENS if theme is Theme.DARK else LIGHT_TOKENS
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: tokens["window"],
        QPalette.ColorRole.WindowText: tokens["text"],
        QPalette.ColorRole.Base: tokens["surface"],
        QPalette.ColorRole.AlternateBase: tokens["surface2"],
        QPalette.ColorRole.ToolTipBase: tokens["surface"],
        QPalette.ColorRole.ToolTipText: tokens["text"],
        QPalette.ColorRole.Text: tokens["text"],
        QPalette.ColorRole.Button: tokens["surface2"],
        QPalette.ColorRole.ButtonText: tokens["text"],
        QPalette.ColorRole.BrightText: "#ffffff",
        QPalette.ColorRole.Highlight: tokens["accent"],
        QPalette.ColorRole.HighlightedText: tokens["selection_text"],
        QPalette.ColorRole.PlaceholderText: tokens["muted"],
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    application.setPalette(palette)
    application.setStyleSheet(_stylesheet(tokens))
    if persist:
        QSettings().setValue("appearance/theme", theme.value)


def _stylesheet(t: dict[str, str]) -> str:
    return f"""
        QMainWindow, QDialog {{ background:{t['window']}; }}

        /* ------------------------------------------------ menus & toolbar */
        QMenuBar {{ background:{t['window']}; color:{t['text']}; padding:2px 6px; }}
        QMenuBar::item {{ padding:5px 10px; border-radius:6px; }}
        QMenuBar::item:selected {{ background:{t['accent_soft']}; color:{t['accent']}; }}
        QMenu {{
            background:{t['surface']}; color:{t['text']};
            border:1px solid {t['border']}; border-radius:10px; padding:6px;
        }}
        QMenu::item {{ padding:6px 26px 6px 12px; border-radius:6px; }}
        QMenu::item:selected {{ background:{t['accent_soft']}; color:{t['accent']}; }}
        QMenu::separator {{ height:1px; background:{t['border']}; margin:5px 8px; }}
        QToolBar#mainToolBar {{
            background:{t['window']}; border:0;
            border-bottom:1px solid {t['border']}; padding:5px 8px; spacing:4px;
        }}
        QToolBar#mainToolBar QToolButton {{
            padding:6px 12px; border-radius:8px; font-weight:600;
            color:{t['text']}; background:transparent;
        }}
        QToolBar#mainToolBar QToolButton:hover {{
            background:{t['accent_soft']}; color:{t['accent']};
        }}
        QToolBar#mainToolBar QToolButton:pressed {{ background:{t['surface2']}; }}
        QToolBar#mainToolBar QToolButton:disabled {{ color:{t['muted']}; }}
        QToolBar::separator {{
            width:1px; background:{t['border']}; margin:6px 6px;
        }}

        /* ------------------------------------------------------ dock chrome */
        QDockWidget {{ color:{t['text']}; titlebar-close-icon:none; }}
        QDockWidget::title {{
            background:{t['surface2']}; padding:8px 12px; font-weight:700;
            border-left:3px solid {t['accent']};
        }}
        QStatusBar {{
            background:{t['window']}; color:{t['muted']};
            border-top:1px solid {t['border']};
        }}
        QStatusBar QLabel {{ color:{t['muted']}; padding:2px 6px; }}
        QSplitter::handle {{ background:transparent; }}

        /* ------------------------------------------------------------ tabs */
        QTabWidget::pane {{
            border:1px solid {t['border']}; border-radius:10px;
            background:{t['surface']}; top:-1px;
        }}
        QTabBar::tab {{
            background:transparent; color:{t['muted']}; font-weight:600;
            padding:7px 14px; margin:2px 2px 4px 2px; border-radius:8px;
        }}
        QTabBar::tab:hover {{ background:{t['surface2']}; color:{t['text']}; }}
        QTabBar::tab:selected {{ background:{t['accent_soft']}; color:{t['accent']}; }}

        /* --------------------------------------------------------- buttons */
        QPushButton {{
            background:{t['surface2']}; color:{t['text']};
            border:1px solid {t['border']}; border-radius:8px;
            padding:6px 14px; font-weight:600;
        }}
        QPushButton:hover {{ border-color:{t['accent']}; background:{t['accent_soft']}; }}
        QPushButton:pressed {{ background:{t['surface']}; }}
        QPushButton:disabled {{ color:{t['muted']}; background:{t['window']}; }}
        QPushButton#runStudyButton {{
            background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t['accent']}, stop:1 {t['accent_strong']});
            color:{t['selection_text']}; font-weight:700; border:0; padding:8px 18px;
            border-radius:9px;
        }}
        QPushButton#runStudyButton:hover {{ background:{t['accent_strong']}; }}
        QPushButton#runStudyButton:disabled {{ background:#64748b; color:#cbd5e1; }}
        QPushButton#gnnTrainButton {{
            background:qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t['violet']}, stop:1 {t['violet_strong']});
            color:{t['selection_text']}; font-weight:700; border:0; padding:8px 18px;
            border-radius:9px;
        }}
        QPushButton#gnnTrainButton:hover {{ background:{t['violet_strong']}; }}
        QPushButton#gnnTrainButton:disabled {{ background:#64748b; color:#cbd5e1; }}

        /* ---------------------------------------------------------- inputs */
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
            background:{t['surface']}; color:{t['text']};
            border:1px solid {t['border']}; border-radius:8px; padding:4px 8px;
            selection-background-color:{t['accent']};
            selection-color:{t['selection_text']};
        }}
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
            border:1px solid {t['accent']};
        }}
        QComboBox QAbstractItemView {{
            background:{t['surface']}; color:{t['text']};
            border:1px solid {t['border']}; border-radius:8px;
            selection-background-color:{t['accent_soft']};
            selection-color:{t['accent']};
        }}

        /* ---------------------------------------------------- progress bar */
        QProgressBar {{
            background:{t['surface2']}; border:1px solid {t['border']};
            border-radius:8px; text-align:center; font-weight:600;
            color:{t['text']}; min-height:20px;
        }}
        QProgressBar::chunk {{
            background:qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 {t['accent']}, stop:1 {t['accent_strong']});
            border-radius:7px; margin:1px;
        }}

        /* ---------------------------------------------------------- tables */
        QTableWidget, QTableView {{
            background:{t['surface']}; alternate-background-color:{t['surface2']};
            gridline-color:{t['border']}; border:1px solid {t['border']};
            border-radius:8px;
            selection-background-color:{t['accent_soft']};
            selection-color:{t['text']};
        }}
        QTableWidget::item {{ padding:5px; }}
        QHeaderView::section {{
            background:{t['surface']}; color:{t['muted']}; font-weight:700;
            padding:8px; border:0; border-bottom:2px solid {t['border']};
        }}
        QTableCornerButton::section {{ background:{t['surface']}; border:0; }}

        /* ----------------------------------------------------- scrollbars */
        QScrollBar:vertical {{
            background:transparent; width:10px; margin:2px;
        }}
        QScrollBar::handle:vertical {{
            background:{t['border']}; border-radius:4px; min-height:30px;
        }}
        QScrollBar::handle:vertical:hover {{ background:{t['muted']}; }}
        QScrollBar:horizontal {{
            background:transparent; height:10px; margin:2px;
        }}
        QScrollBar::handle:horizontal {{
            background:{t['border']}; border-radius:4px; min-width:30px;
        }}
        QScrollBar::handle:horizontal:hover {{ background:{t['muted']}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ height:0; width:0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}

        /* ------------------------------------------------- text & lists */
        QTextBrowser {{
            background:{t['surface']}; color:{t['text']};
            border:1px solid {t['border']}; border-radius:8px; padding:6px;
        }}
        QListWidget {{
            background:{t['surface']}; color:{t['text']};
            border:1px solid {t['border']}; border-radius:8px; padding:2px;
        }}
        QListWidget::item {{ padding:6px; margin:2px; border-radius:6px; }}
        QListWidget::item:hover {{ background:{t['surface2']}; }}
        QListWidget::item:selected {{
            background:{t['accent_soft']}; color:{t['accent']};
        }}
        QListWidget#componentPalette {{ border:0; padding:4px; background:{t['surface']}; }}
        QListWidget#componentPalette::item {{ padding:6px; margin:3px; border-radius:10px; }}
        QListWidget#componentPalette::item:hover {{
            background:{t['accent_soft']}; color:{t['accent']};
        }}
        QListWidget#componentPalette::item:selected {{
            background:{t['accent_soft']}; color:{t['accent']};
        }}

        /* ------------------------------------------------- cards & badges */
        QWidget#componentGuide {{
            background:{t['surface']}; color:{t['text']};
            border:1px solid {t['border']}; border-radius:10px;
        }}
        QFrame#gnnCard {{
            background:{t['surface']}; border:1px solid {t['border']};
            border-radius:10px;
        }}
        QLabel#cardTitle {{
            color:{t['muted']}; font-size:11px; font-weight:700;
        }}
        QLabel#metricValue {{
            color:{t['violet']}; font-size:19px; font-weight:800;
        }}
        QLabel#dragHelp {{
            background:{t['surface']}; color:{t['text']};
            border:2px solid {t['accent']}; border-radius:10px; padding:12px;
        }}
        QLabel#hintText {{ color:{t['muted']}; font-size:11px; }}
        QToolTip {{
            background:{t['surface']}; color:{t['text']};
            border:1px solid {t['accent']}; padding:7px;
        }}
    """
