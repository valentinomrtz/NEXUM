@echo off
REM One-shot setup for VJ Visuals Generator on Windows (cmd.exe).
REM Usage: setup.bat

echo == VJ Visuals Generator setup ==

if not exist .venv (
    echo Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo Upgrading pip...
python -m pip install --upgrade pip >nul

echo Removing any previously (failed) installed 'pygame' package...
pip uninstall -y pygame >nul 2>nul

echo Installing dependencies...
pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo Install still failed.
    echo This usually means your Python version is too new for a prebuilt wheel yet.
    echo Fix:
    echo   1. Install Python 3.12 from https://www.python.org/downloads/
    echo      (tick "Add python.exe to PATH" during install^)
    echo   2. Delete the .venv folder in this project
    echo   3. Run:  py -3.12 -m venv .venv
    echo   4. Re-run this script
    exit /b 1
)

echo.
echo Setup complete! Run the app with:
echo     python main.py
