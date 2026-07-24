# Developer and Windows packaging guide

## Supported environment

- Windows 10 or 11, 64-bit
- Python 3.12, 64-bit
- PowerShell
- Inno Setup 6 only for the final installer step

The source also passes its tests on Python 3.13, but release builds target 3.12 for dependency stability.

## Development setup

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -e ".[dev]"
```

Run the application and test suite:

```powershell
.venv\Scripts\python -m power_system_studio
.venv\Scripts\python -m pytest
```

Run a focused numerical test:

```powershell
.venv\Scripts\python -m pytest tests\integration\test_load_flow.py -v
```

## Executable build

`packaging/build_executable.ps1` runs the checked-in PyInstaller spec. The onedir form is intentional: Qt plugins are more transparent to diagnose and startup is faster than a one-file self-extracting executable.

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_executable.ps1
dist\FourBusPowerSystemStudio\FourBusPowerSystemStudio.exe
```

The executable includes Qt, NumPy, and the sample projects; installed users do not need Python.

## Installer build

Install Inno Setup 6, then run:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_installer.ps1
```

The script invokes `ISCC.exe` on `packaging/installer.iss`. The installer provides a Start Menu shortcut, an optional desktop shortcut, uninstaller, and sample-project directory. Projects/logs/recovery files belong under the user profile, never under Program Files.

## Troubleshooting

- **Qt platform plugin error:** delete old `build`/`dist` output and rebuild in the clean 3.12 environment. Do not copy an executable between virtual environments.
- **NumPy DLL load failure:** confirm that Python and Windows are both 64-bit and rebuild rather than manually copying DLLs.
- **Inno Setup not found:** install Inno Setup 6 in its default location or set `INNO_SETUP_COMPILER` to the full `ISCC.exe` path.
- **Antivirus flags a development build:** code-sign release executable and installer with an organizational certificate. Unsigned PyInstaller binaries can trigger reputation warnings.
- **Application does not start:** launch the executable from PowerShell and inspect the rotating log under `%LOCALAPPDATA%\FourBusPowerSystemStudio\Logs`.

## Release checklist

1. Run all tests on Python 3.12.
2. Open every sample and run the implemented study.
3. Build the executable from a clean environment.
4. Smoke-test on a Windows machine without Python.
5. Build/sign the installer and test install, shortcuts, upgrade, and uninstall.
6. Confirm user projects and recovery files survive uninstall.
