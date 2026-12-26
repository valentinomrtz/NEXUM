# One-shot setup for VJ Visuals Generator on Windows (PowerShell).
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File setup.ps1
#
# Creates/activates a virtual environment and installs dependencies,
# working around the common "Failed to build 'pygame'" error that happens
# on brand-new Python releases that don't have a prebuilt wheel yet.

$ErrorActionPreference = "Continue"

Write-Host "== VJ Visuals Generator setup ==" -ForegroundColor Cyan

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment (.venv)..."
    python -m venv .venv
}

Write-Host "Activating virtual environment..."
& .\.venv\Scripts\Activate.ps1

Write-Host "Upgrading pip..."
python -m pip install --upgrade pip | Out-Null

Write-Host "Removing any previously (failed) installed 'pygame' package..."
pip uninstall -y pygame 2>$null | Out-Null

Write-Host "Installing dependencies..."
pip install -r requirements.txt
$installOk = $LASTEXITCODE -eq 0

if (-not $installOk) {
    Write-Host ""
    Write-Host "Install still failed." -ForegroundColor Yellow
    Write-Host "This usually means your Python version is too new for any of the" -ForegroundColor Yellow
    Write-Host "dependencies to have a prebuilt wheel yet. Fix:" -ForegroundColor Yellow
    Write-Host "  1. Install Python 3.12 from https://www.python.org/downloads/"
    Write-Host "     (tick 'Add python.exe to PATH' during install)"
    Write-Host "  2. Delete the .venv folder in this project"
    Write-Host "  3. Run:  py -3.12 -m venv .venv"
    Write-Host "  4. Re-run this script"
    exit 1
}

Write-Host ""
Write-Host "Setup complete! Run the app with:" -ForegroundColor Green
Write-Host "    python main.py"
