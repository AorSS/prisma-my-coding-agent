@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Prisma AI Control Center — Smart Launcher

echo ============================================================
echo   Prisma AI Control Center — 1-Click Smart Launcher (Windows)
echo ============================================================

set "PYTHON_CMD="
py -3.12 -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1 && set "PYTHON_CMD=py -3.12"
if "%PYTHON_CMD%"=="" (
    py -3 -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1 && set "PYTHON_CMD=py -3"
)
if "%PYTHON_CMD%"=="" (
    python -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1 && set "PYTHON_CMD=python"
)

if "%PYTHON_CMD%"=="" (
    echo [INFO] Python 3.10+ not found. Attempting automatic installation via winget...
    where winget >nul 2>&1
    if not errorlevel 1 (
        winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
        set "PATH=%LOCALAPPDATA%\Programs\Python\Python312;%LOCALAPPDATA%\Programs\Python\Python312\Scripts;%PATH%"
        py -3 -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1 && set "PYTHON_CMD=py -3"
        if "!PYTHON_CMD!"=="" (
            python -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1 && set "PYTHON_CMD=python"
        )
    )
)

if "%PYTHON_CMD%"=="" (
    echo [ERROR] Python 3.10+ is required and could not be auto-installed.
    echo Opening https://www.python.org/downloads/ — check "Add python.exe to PATH" during install.
    start "" "https://www.python.org/downloads/"
    pause
    exit /b 1
)

%PYTHON_CMD% scripts\bootstrap.py --open %*
if errorlevel 1 (
    echo.
    echo [ERROR] Prisma exited with an error. See details above.
    pause
    exit /b 1
)
