# PyInstaller specification for the Windows onedir distribution.

from pathlib import Path

project_root = Path(SPECPATH).parent
entry_point = project_root / "power_system_studio" / "app" / "main.py"

analysis = Analysis(
    [str(entry_point)],
    pathex=[str(project_root)],
    binaries=[],
    datas=[
        (str(project_root / "examples"), "examples"),
        (str(project_root / "docs" / "user_manual.md"), "docs"),
        (str(project_root / "assets" / "app_icon.svg"), "assets"),
        (str(project_root / "LICENSE"), "."),
        (str(project_root / "THIRD_PARTY_NOTICES.md"), "."),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "coverage"],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(analysis.pure)

executable = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="FourBusPowerSystemStudio",
    icon=str(project_root / "assets" / "app_icon.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    version=str(project_root / "packaging" / "version_info.txt"),
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
)

collection = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="FourBusPowerSystemStudio",
)
