param([switch]$Offline)
$ErrorActionPreference = 'Stop'
$composeFile = Join-Path $PSScriptRoot 'compose.yml'
$reports = Join-Path $PSScriptRoot '..\..\artifacts\after'
$reports = (New-Item -ItemType Directory -Force -Path $reports).FullName
$scanner = 'aquasec/trivy:0.74.0@sha256:62b1e65e8869bc4b4c6aa4fa2b21595256c7c2f6018a9d9ad61caf87187c1969'
$cache = 'type=volume,source=sdlc8-audit-trivy-cache,target=/root/.cache/trivy'
$output = "type=bind,source=$reports,target=/reports"
$project = docker compose -f $composeFile config --format json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $project.name -notmatch '^sdlc8-[a-z0-9-]+$') {
    throw 'Choose a dedicated sdlc8- Compose project.'
}
if (-not $Offline) {
    docker run --rm --mount $cache $scanner image --download-db-only --timeout 5m --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Trivy database download failed.' }
}
$run = @('run', '--rm', '--network', 'none', '--mount', $output, '--mount', $cache)
foreach ($name in @('web', 'db')) {
    $container = docker compose -f $composeFile ps -q $name
    if ($LASTEXITCODE -ne 0 -or -not $container) { throw "Start the $name container first." }
    $imageId = docker inspect --format '{{.Image}}' $container
    if ($LASTEXITCODE -ne 0) { throw "Image lookup failed for $name." }
    $fileName = "$name-$([guid]::NewGuid().ToString('N')).tar"
    $archive = Join-Path $reports $fileName
    try {
        docker image save -o $archive $imageId
        if ($LASTEXITCODE -ne 0) { throw "Cannot export the $name image." }
        docker @run $scanner image --input "/reports/$fileName" --cache-backend memory --offline-scan --skip-db-update --skip-version-check --disable-telemetry --scanners vuln --timeout 8m --format json --output "/reports/$name.json"
        if ($LASTEXITCODE -ne 0) { throw "Trivy scan failed for $name." }
        Write-Output "Trivy $name exit 0 ($imageId)"
    } finally {
        if (Test-Path -LiteralPath $archive) { Remove-Item -LiteralPath $archive }
    }
}
$dockerfile = Join-Path $PSScriptRoot 'Dockerfile'
$webMount = "type=bind,source=$dockerfile,target=/config/web/Dockerfile,readonly"
$dbFile = Join-Path $PSScriptRoot 'database\Dockerfile'
$dbMount = "type=bind,source=$dbFile,target=/config/db/Dockerfile,readonly"
docker @run --mount $webMount --mount $dbMount $scanner config --skip-check-update --skip-version-check --disable-telemetry --timeout 5m --format json --output /reports/dockerfile.json /config
if ($LASTEXITCODE -ne 0) { throw 'Dockerfile scan failed.' }
Write-Output 'Trivy Dockerfile exit 0'
docker @run $scanner --version | Tee-Object -FilePath (Join-Path $reports 'trivy-version.txt')
if ($LASTEXITCODE -ne 0) { throw 'Trivy version check failed.' }
$python = Join-Path $PSScriptRoot '..\..\.venv\Scripts\python.exe'
& $python (Join-Path $PSScriptRoot 'summarize.py') $reports
exit $LASTEXITCODE
