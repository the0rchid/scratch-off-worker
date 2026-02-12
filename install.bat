@echo off
REM Quick install script for puzzle-worker on Windows
echo ============================================
echo   Bitcoin Puzzle Worker - Installer
echo ============================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

echo Installing puzzle-worker...
pip install "%~dp0." --quiet
if errorlevel 1 (
    echo.
    echo ERROR: Installation failed.
    pause
    exit /b 1
)

echo.
echo Installation complete!
echo.
echo Usage:
echo   puzzle-worker --server http://YOUR-SERVER:9000 --bitcrack cuBitCrack.exe
echo.
echo Make sure cuBitCrack.exe is in your PATH or specify the full path.
pause
