$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
function CheckExit([string]$step) { if ($LASTEXITCODE) { throw "$step failed" } }
$trivy = 'aquasec/trivy@sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c'
New-Item -ItemType Directory -Force artifacts/labs4-8, .tmp/sast-input, .cache/trivy | Out-Null
& .venv/Scripts/python.exe lab8/verify.py
CheckExit 'container audit/persistence'
docker save sdlc-lab8-site:local -o artifacts/labs4-8/site-image.tar
CheckExit 'image export'
docker export sdlc-lab8-site-app-1 -o artifacts/labs4-8/site-rootfs.tar
CheckExit 'container export'
docker run --rm -e TRIVY_NO_PROGRESS=true -v "${PWD}/artifacts/labs4-8:/output" -v "${PWD}/.cache/trivy:/root/.cache/trivy" $trivy image --input /output/site-image.tar --scanners vuln --format json --output /output/trivy-image.json
CheckExit 'image scan'
docker run --rm -e TRIVY_NO_PROGRESS=true -v "${PWD}/artifacts/labs4-8:/output" -v "${PWD}/.cache/trivy:/root/.cache/trivy" --entrypoint sh $trivy -c 'mkdir /tmp/rootfs && tar -xf /output/site-rootfs.tar -C /tmp/rootfs && trivy rootfs /tmp/rootfs --scanners vuln --format json --output /output/trivy-container.json'
CheckExit 'container scan'
docker run --rm -e TRIVY_NO_PROGRESS=true -v "${PWD}/lab8:/src:ro" -v "${PWD}/artifacts/labs4-8:/output" -v "${PWD}/.cache/trivy:/root/.cache/trivy" $trivy config /src --format json --output /output/trivy-config.json
CheckExit 'config scan'
