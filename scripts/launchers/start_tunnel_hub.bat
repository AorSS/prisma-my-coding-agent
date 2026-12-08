@echo off
cd /d "%~dp0..\.."
echo === Prisma Standalone Tunnel ^& Reverse Proxy Hub ===
set "HUB_ARGS="
if not "%~1"=="" set "HUB_ARGS=%HUB_ARGS% --port %~1"
if not "%~2"=="" set "HUB_ARGS=%HUB_ARGS% --prisma-port %~2"
python tunnel_hub.py %HUB_ARGS%
pause
