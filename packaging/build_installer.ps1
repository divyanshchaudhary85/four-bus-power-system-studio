$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ApplicationExe = Join-Path $ProjectRoot "dist\FourBusPowerSystemStudio\FourBusPowerSystemStudio.exe"
if (-not (Test-Path -LiteralPath $ApplicationExe)) {
    throw "Packaged application not found. Run packaging\build_executable.ps1 first."
}

$Compiler = $env:INNO_SETUP_COMPILER
if ([string]::IsNullOrWhiteSpace($Compiler)) {
    $Compiler = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
}
if (-not (Test-Path -LiteralPath $Compiler)) {
    throw "Inno Setup 6 compiler not found. Install it or set INNO_SETUP_COMPILER to ISCC.exe."
}

Push-Location $PSScriptRoot
try {
    & $Compiler "installer.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup build failed." }
    Write-Host "Installer created under dist\installer"
}
finally {
    Pop-Location
}

