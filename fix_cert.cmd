@echo off
cd /d "%~dp0"

set GAME_DIR=C:\Program Files (x86)\Steam\steamapps\common\BigfootContent
set CACERT="%GAME_DIR%\Engine\Content\Certificates\ThirdParty\cacert.pem"

net session >nul 2>&1
if %errorLevel% == 0 (
    echo Running as administrator.
) else (
    echo ERROR: This script must be run as Administrator to write to Program Files.
    echo Right-click Command Prompt or PowerShell and choose "Run as administrator".
    pause
    exit /b 1
)

echo Backing up cacert.pem...
if not exist "%CACERT%.orig" copy "%CACERT%" "%CACERT%.orig"

echo Downloading Let's Encrypt ISRG Root X1...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://letsencrypt.org/certs/isrgrootx1.pem' -OutFile '%TEMP%\isrgrootx1.pem'"

echo Appending to cacert.pem...
echo. >> "%CACERT%"
echo # Let's Encrypt ISRG Root X1 >> "%CACERT%"
type "%TEMP%\isrgrootx1.pem" >> "%CACERT%"

echo Done. Relaunch the game via launch.cmd
pause