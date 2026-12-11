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
    # Installer tragen uv in den Benutzer-PATH ein (winget: ...\WinGet\Packages\astral-sh.uv_...); diese Sitzung neu laden.
    $env:Path = @(
        "$env:USERPROFILE\.local\bin",
        [Environment]::GetEnvironmentVariable("Path", "User"),
        [Environment]::GetEnvironmentVariable("Path", "Machine")
    ) -join ";"
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        throw "uv installiert, aber nicht gefunden: neues Terminal oeffnen und erneut starten / uv installed but not found: open a new terminal and run again"
    }
}

uv --version
uv sync --extra gui --extra analysis
uv run pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests fehlgeschlagen / tests failed" }

Write-Host ""
Write-Host "Fertig / Done. Start: uv run checkmate-pulsbit-ecg-gui"
