@echo off
chcp 65001 >nul
cd /d "%~dp0..\.."
echo === Zero Black-Box Multi-Agent TUI (Windows) ===

set PYTHON_CMD=
where py >nul 2>&1 && set PYTHON_CMD=py -3
if "%PYTHON_CMD%"=="" (
    where python >nul 2>&1 && set PYTHON_CMD=python
)
if "%PYTHON_CMD%"=="" (
    echo [ERROR] ไม่พบ Python บนเครื่อง กรุณาติดตั้ง Python 3.10+
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo กำลังสร้าง Virtual Environment (.venv)...
    %PYTHON_CMD% -m venv .venv
)

echo กำลังตรวจสอบและติดตั้งไลบรารี (รวม textual)...
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt

".venv\Scripts\python.exe" run.py --tui %*
if errorlevel 1 pause
