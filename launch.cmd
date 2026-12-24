@echo off
REM Pegasus Remover 9000 - Game Launcher
REM Points the game at the hosted backend, then injects OnlineFix.dll and launches.

set "BACKEND_HOST=pegasus-remover-9000.onrender.com"
set "FIXDIR=%~dp0"

echo Backend target: %BACKEND_HOST%
echo %BACKEND_HOST% > "%FIXDIR%bigfoot_backend.ini.tmp"
(
  echo [backend]
  echo server=%BACKEND_HOST%
) > "%FIXDIR%bigfoot_backend.ini"

powershell -ExecutionPolicy Bypass -File "%FIXDIR%tools\launch_game.ps1" -FixDir "%FIXDIR:~0,-1%"
pause