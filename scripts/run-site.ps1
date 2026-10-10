param([ValidateSet('start','stop')][string]$Action='start')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force .state/site | Out-Null
if (-not (Test-Path .state/labs.env)) { 'LAB_ADMIN_PASSWORD=password' | Set-Content -Encoding ascii .state/labs.env }
if ($Action -eq 'stop') { docker compose --env-file .state/labs.env -f lab8/compose.yaml stop }
else { docker compose --env-file .state/labs.env -f lab8/compose.yaml up -d --build --wait }
exit $LASTEXITCODE
