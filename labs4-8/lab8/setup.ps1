$ErrorActionPreference = 'Stop'
if ($env:COMPOSE_PROJECT_NAME -and $env:COMPOSE_PROJECT_NAME -notmatch '^sdlc8-[a-z0-9-]+$') {
    throw 'Use a separate Compose project name beginning with sdlc8-.'
}
$secretDirectory = Join-Path $PSScriptRoot '.secrets'
New-Item -ItemType Directory -Force -Path $secretDirectory | Out-Null
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
    foreach ($name in ('db_password', 'app_password')) {
        $path = Join-Path $secretDirectory $name
        if (-not (Test-Path -LiteralPath $path)) {
            $bytes = New-Object byte[] 32
            $rng.GetBytes($bytes)
            [IO.File]::WriteAllText($path, [Convert]::ToBase64String($bytes))
        }
    }
} finally {
    $rng.Dispose()
}
$composeFile = Join-Path $PSScriptRoot 'compose.yml'
docker compose -f $composeFile config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
docker compose -f $composeFile up --build --wait --wait-timeout 120
exit $LASTEXITCODE
