@echo off
setlocal enabledelayedexpansion

echo ============================================
echo   MAPLEAD Windows Build Script
echo ============================================

if not exist ".venv" (
    echo [1/4] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment. Ensure Python 3.12+ is installed.
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo [2/4] Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies.
    exit /b 1
)

echo [3/4] Running automated test suite...
pytest -v
if errorlevel 1 (
    echo ERROR: Tests failed. Aborting build.
    exit /b 1
)

echo [4/4] Building Windows executable with PyInstaller...
pyinstaller --noconfirm --clean maplead.spec
if errorlevel 1 (
    echo ERROR: PyInstaller build failed.
    exit /b 1
)

echo.
echo Build succeeded!
echo Executable location: dist\MAPLEAD\MAPLEAD.exe
endlocal
