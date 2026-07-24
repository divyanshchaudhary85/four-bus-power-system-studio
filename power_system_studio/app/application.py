"""Qt application factory, logging, and visual defaults."""

import logging
from logging.handlers import RotatingFileHandler

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from power_system_studio.app.configuration import (
    APPLICATION_NAME,
    APPLICATION_VERSION,
    ORGANIZATION_NAME,
    bundled_resource,
    user_data_directory,
)
from power_system_studio.ui.theme import apply_theme, current_theme


def configure_file_logging() -> None:
    """Create a bounded per-user diagnostic log without writing under Program Files."""

    log_directory = user_data_directory() / "Logs"
    try:
        log_directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            log_directory / "power_system_studio.log",
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
    except OSError:
        # A locked-down classroom profile must still be able to launch the app.
        return
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if not any(isinstance(item, RotatingFileHandler) for item in root.handlers):
        root.addHandler(handler)


def create_application(arguments: list[str]) -> QApplication:
    """Create the sole QApplication instance with installation metadata."""

    configure_file_logging()
    application = QApplication(arguments)
    application.setApplicationDisplayName(APPLICATION_NAME)
    application.setApplicationName(APPLICATION_NAME)
    application.setApplicationVersion(APPLICATION_VERSION)
    application.setOrganizationName(ORGANIZATION_NAME)
    application.setWindowIcon(QIcon(str(bundled_resource("assets", "app_icon.svg"))))
    application.setFont(QFont("Segoe UI", 10))
    apply_theme(application, current_theme(), persist=False)
    return application
