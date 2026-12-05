$ErrorActionPreference = 'Stop'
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
docker compose -f (Join-Path $PSScriptRoot 'compose.yml') up --build --wait --wait-timeout 90
exit $LASTEXITCODE
