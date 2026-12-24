# Install the local backend into the game.
#   -GamePath    game install folder (default: Steam library copy)
#   -BackendHost optional; when given also writes bigfoot_backend.ini next to
#                OnlineFix.dll so the game's bigfoot-game.com requests go to
#                that machine instead of 127.0.0.1 (friends joining a host).

param(
    [string]$GamePath = 'C:\Program Files (x86)\Steam\steamapps\common\BigfootContent',
    [string]$BackendHost = ''
)

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$fixDir = Split-Path -Parent $here
$game = $GamePath
$cacert = "$game\Engine\Content\Certificates\ThirdParty\cacert.pem"
$caPem  = Join-Path $here 'certs\ca.pem'
$gameIni = "$env:LOCALAPPDATA\BIGFOOT\Saved\Config\Windows\Game.ini"

if (-not (Test-Path $caPem)) { throw "missing $caPem - start server.py once to generate certs" }

# 1. trust the local CA in the game's curl bundle
if (-not (Test-Path "$cacert.orig")) { Copy-Item $cacert "$cacert.orig" }
$bundle = Get-Content $cacert -Raw
$ca = Get-Content $caPem -Raw
$marker = '# BIGFOOT local backend CA'
if ($bundle -notmatch [regex]::Escape($marker)) {
    Add-Content -Path $cacert -Value "`n$marker`n$ca"
    Write-Output "cacert.pem: local CA appended"
} else {
    Write-Output "cacert.pem: local CA already present"
}

# 2. point every backend URL at the local server
$dir = Split-Path -Parent $gameIni
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$section = @'
[/Script/BIGFOOT.BackendSettings]
AuthUrl=https://127.0.0.1:8443
EconomyUrl=https://127.0.0.1:8443
ProfileUrl=https://127.0.0.1:8443
SocialUrl=https://127.0.0.1:8443
MatchmakingUrl=https://127.0.0.1:8443
NotificationUrl=https://127.0.0.1:8443
NotificationWebSocketUrl=wss://127.0.0.1:8443
GatewayUrl=https://127.0.0.1:8443
'@

$existing = if (Test-Path $gameIni) { Get-Content $gameIni -Raw } else { '' }
if ($existing -match '\[/Script/BIGFOOT\.BackendSettings\]') {
    Write-Output "Game.ini: BackendSettings section already present (left untouched)"
} else {
    Add-Content -Path $gameIni -Value $section
    Write-Output "Game.ini: BackendSettings written"
}

# 3. optional: point the injected OnlineFix.dll at a remote backend (shared host)
if ($BackendHost) {
    $iniPath = Join-Path $fixDir 'bigfoot_backend.ini'
    Set-Content -Path $iniPath -Encoding ascii -Value "[backend]`nserver=$BackendHost"
    Write-Output "bigfoot_backend.ini: server=$BackendHost ($iniPath)"
}
Write-Output "done"
