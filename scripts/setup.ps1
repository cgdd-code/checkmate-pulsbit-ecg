# Einrichtung fuer Windows: uv (falls noetig), Python 3.12, Abhaengigkeiten inkl. Oberflaeche, Tests.
# Setup for Windows: uv (if missing), Python 3.12, dependencies incl. GUI, tests.
# Aufruf / usage:  powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        winget install --id=astral-sh.uv -e --accept-source-agreements --accept-package-agreements
    } else {
        Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    }
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

uv --version
uv sync --extra gui --extra analysis
uv run pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests fehlgeschlagen / tests failed" }

Write-Host ""
Write-Host "Fertig / Done. Start: uv run checkmate-pulsbit-ecg-gui"
