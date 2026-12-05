$ErrorActionPreference = 'Stop'
$reports = Join-Path $PSScriptRoot 'artifacts'
$scanner = 'aquasec/trivy:0.74.0'
New-Item -ItemType Directory -Force -Path $reports | Out-Null
$reportMount = "type=bind,source=$reports,target=/reports"
$cacheMount = 'type=volume,source=sdlc-lab8-trivy-cache,target=/root/.cache/trivy'

foreach ($target in @(
    @{ Name = 'web'; Image = 'sdlc-lab8-web:local' }
    @{ Name = 'db'; Image = 'postgres:17.12-bookworm' }
)) {
    $name = $target.Name
    $archive = Join-Path $reports "$name-image.tar"
    docker image save --output $archive $target.Image
    if ($LASTEXITCODE -ne 0) { throw "Could not save image $($target.Image)." }
    try {
        $scanArgs = @('image', '--input', "/reports/$name-image.tar", '--scanners', 'vuln',
                      '--timeout', '10m', '--format', 'json', '--output', "/reports/$name-vulnerabilities.json")
        docker run --rm --mount $reportMount --mount $cacheMount $scanner @scanArgs
        if ($LASTEXITCODE -ne 0) { throw "Image scan failed: $name" }
    } finally {
        Remove-Item -LiteralPath $archive
    }
}

$dockerfile = Join-Path $PSScriptRoot 'Dockerfile'
$configMount = "type=bind,source=$dockerfile,target=/config/Dockerfile,readonly"
docker run --rm --mount $reportMount --mount $cacheMount --mount $configMount $scanner config --timeout 5m --format json --output /reports/web-dockerfile.json /config
if ($LASTEXITCODE -ne 0) { throw 'Dockerfile scan failed.' }
