"""Application-wide constants that are not engineering model data."""

from pathlib import Path
import sys

APPLICATION_NAME = "Four Bus Power System Studio"
APPLICATION_VERSION = "0.4.1"
ORGANIZATION_NAME = "Four Bus Power System Studio"
MAX_BUSES = 4
PROJECT_EXTENSION = ".psstudio.json"


def user_data_directory() -> Path:
    """Return the writable per-user data directory used after installation."""

    import os

    root = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    return root / "FourBusPowerSystemStudio"


def bundled_resource(*parts: str) -> Path:
    """Resolve a source-tree or PyInstaller-bundled read-only resource."""

    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return bundle_root.joinpath(*parts)
