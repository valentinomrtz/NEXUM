# Builds a standalone Windows .exe (no Python install required to run it)
# using PyInstaller. Run this from the project root, after setup.ps1 has
# already created a working .venv.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File build_exe.ps1

$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    Write-Host "No .venv found — run setup.ps1 first." -ForegroundColor Red
    exit 1
}

& .\.venv\Scripts\Activate.ps1

Write-Host "Installing PyInstaller..."
pip install --quiet pyinstaller

Write-Host "Building VJVisualsGenerator.exe (this can take a minute)..."
pyinstaller --onefile --name VJVisualsGenerator --collect-all soundcard --collect-all pygame --collect-all numpy main.py

if (Test-Path "dist\VJVisualsGenerator.exe") {
    Write-Host ""
    Write-Host "Done! Your executable is at: dist\VJVisualsGenerator.exe" -ForegroundColor Green
    Write-Host "You can copy just that one file anywhere and double-click it to run."
    Write-Host "(Windows SmartScreen may warn it's from an unknown publisher the first"
    Write-Host " time — click 'More info' -> 'Run anyway'; that's expected for an"
    Write-Host " unsigned/self-built .exe, not a sign of a problem.)"
} else {
    Write-Host "Build failed — scroll up for the PyInstaller error." -ForegroundColor Red
    exit 1
}
