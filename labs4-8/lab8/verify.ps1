$ErrorActionPreference = 'Stop'
$composeFile = Join-Path $PSScriptRoot 'compose.yml'
$site = 'http://127.0.0.1:8088'
$note = "Persistence check $([guid]::NewGuid().ToString('N'))"

function Get-ServiceId($service) {
    $id = docker compose -f $composeFile ps -q $service
    if ($LASTEXITCODE -ne 0 -or -not $id) { throw "Service not running: $service" }
    return $id
}

$webId = Get-ServiceId web
$databaseId = Get-ServiceId db
$web = (docker inspect $webId | ConvertFrom-Json)[0]
$database = (docker inspect $databaseId | ConvertFrom-Json)[0]
$frontend = $web.NetworkSettings.Ports.'8080/tcp'
if (
    $web.Config.User -ne '10001:10001' -or
    $web.HostConfig.Privileged -or
    -not $web.HostConfig.ReadonlyRootfs -or
    'ALL' -notin $web.HostConfig.CapDrop -or
    'no-new-privileges:true' -notin $web.HostConfig.SecurityOpt -or
    @($frontend).Count -ne 1 -or $frontend[0].HostIp -ne '127.0.0.1'
) { throw 'The web container did not pass the runtime configuration check.' }
if (
    $database.HostConfig.Privileged -or
    $database.NetworkSettings.Ports.'5432/tcp' -or
    -not ($database.Mounts | Where-Object { $_.Type -eq 'volume' -and $_.Destination -eq '/var/lib/postgresql/data' })
) { throw 'The database container did not pass the runtime configuration check.' }

$internal = docker network inspect sdlc-lab8_database --format '{{.Internal}}'
if ($LASTEXITCODE -ne 0 -or $internal -ne 'true') { throw 'The database network is not internal.' }
$health = Invoke-RestMethod "$site/health"
if ($health.status -ne 'ok') { throw 'The app cannot query PostgreSQL.' }
'PASS: web UID=10001, read-only root, no capabilities, loopback port'
'PASS: PostgreSQL has no published port, uses internal network and named volume'

Invoke-WebRequest -UseBasicParsing -Uri "$site/notes" -Method Post -Headers @{ Origin = $site } -Body @{ body = $note } | Out-Null
if (-not (Invoke-WebRequest -UseBasicParsing "$site/").Content.Contains($note)) {
    throw 'The new note is missing.'
}
docker compose -f $composeFile up --no-deps --force-recreate --wait --wait-timeout 60 db
if ($LASTEXITCODE -ne 0) { throw 'Database recreation failed.' }
if ((Get-ServiceId db) -eq $databaseId) { throw 'The database container did not change.' }
if (-not (Invoke-WebRequest -UseBasicParsing "$site/").Content.Contains($note)) {
    throw 'The note was lost after database recreation.'
}
'PASS: note survived recreation of the PostgreSQL container'
