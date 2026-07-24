"""Desktop executable entry point."""

from __future__ import annotations

import sys

from power_system_studio.app.application import create_application
from power_system_studio.ui.main_window import MainWindow


def main() -> int:
    """Start the desktop application and return the Qt exit code."""

    application = create_application(sys.argv)
    window = MainWindow()
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())

