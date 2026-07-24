"""Release metadata stays synchronized across Python and Windows packaging."""

from pathlib import Path
import re
import tomllib

from power_system_studio import __version__
from power_system_studio.app.configuration import APPLICATION_VERSION


ROOT = Path(__file__).resolve().parents[2]


def test_release_version_is_consistent() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    installer = (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8")
    version_info = (ROOT / "packaging" / "version_info.txt").read_text(
        encoding="utf-8"
    )

    assert __version__ == APPLICATION_VERSION
    assert pyproject["project"]["version"] == APPLICATION_VERSION
    assert (
        re.search(r'#define MyAppVersion "([^"]+)"', installer).group(1)
        == APPLICATION_VERSION
    )
    assert f"FileVersion', u'{APPLICATION_VERSION}'" in version_info
    assert f"ProductVersion', u'{APPLICATION_VERSION}'" in version_info


def test_windows_application_icon_assets_exist() -> None:
    assert (ROOT / "assets" / "app_icon.svg").stat().st_size > 1_000
    assert (ROOT / "assets" / "app_icon.ico").stat().st_size > 1_000
