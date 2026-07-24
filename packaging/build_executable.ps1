$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$SpecPath = Join-Path $PSScriptRoot "power_system_studio.spec"
$TestTempPath = Join-Path ([System.IO.Path]::GetTempPath()) "four-bus-studio-build-tests"

if (-not (Test-Path -LiteralPath $PythonPath)) {
    throw "Virtual environment not found. Follow docs\developer_guide.md first."
}

Push-Location $ProjectRoot
try {
    # An explicit base avoids collisions with temp/cache folders created by a
    # different Windows account (common in managed build and classroom tools).
    & $PythonPath -m pytest --basetemp $TestTempPath -p no:cacheprovider
    if ($LASTEXITCODE -ne 0) { throw "Tests failed; executable build stopped." }
    & $PythonPath -m PyInstaller --noconfirm --clean $SpecPath
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
    Write-Host "Executable created at dist\FourBusPowerSystemStudio\FourBusPowerSystemStudio.exe"
}
finally {
    Pop-Location
}
