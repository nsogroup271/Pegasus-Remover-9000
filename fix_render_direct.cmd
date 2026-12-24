@echo off
cd /d "%~dp0"

set "GAME_INI=%LOCALAPPDATA%\BIGFOOT\Saved\Config\Windows\Game.ini"
set "BACKEND=https://pegasus-remover-9000.onrender.com"

if not exist "%GAME_INI%" (
    echo ERROR: Game.ini not found at %GAME_INI%
    echo Launch the game once to generate it, then re-run this script.
    pause
    exit /b 1
)

echo Rewriting Game.ini BackendSettings to point directly at Render...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ini = '%GAME_INI%';" ^
    "$c = Get-Content $ini -Raw;" ^
    "$section = @'" + @"
[/Script/BIGFOOT.BackendSettings]
AuthUrl=https://pegasus-remover-9000.onrender.com
EconomyUrl=https://pegasus-remover-9000.onrender.com
ProfileUrl=https://pegasus-remover-9000.onrender.com
SocialUrl=https://pegasus-remover-9000.onrender.com
MatchmakingUrl=https://pegasus-remover-9000.onrender.com
NotificationUrl=https://pegasus-remover-9000.onrender.com
NotificationWebSocketUrl=wss://pegasus-remover-9000.onrender.com
GatewayUrl=https://pegasus-remover-9000.onrender.com
"@ + "';" ^
    "if ($c -match '\[/Script/BIGFOOT\.BackendSettings\]') {" ^
    "  $c = $c -replace '(?s)\[/Script/BIGFOOT\.BackendSettings\].*?(?=\r?\n\[|\z)', $section;" ^
    "} else {" ^
    "  $c = $c + "`r`n" + $section;" ^
    "}" ^
    "Set-Content -Path $ini -Value $c -Encoding UTF8;" ^
    "Write-Output 'Game.ini updated'"

echo.
echo Ensuring bigfoot_backend.ini points at Render...
(
    echo [backend]
    echo server=pegasus-remover-9000.onrender.com
) > bigfoot_backend.ini

echo.
echo Done. Relaunch the game via launch.cmd or the Start Menu shortcut.
echo Note: The PUID report (port 8085) won't work on Render, so private
echo match allowlists may be limited, but basic online should work.
pause