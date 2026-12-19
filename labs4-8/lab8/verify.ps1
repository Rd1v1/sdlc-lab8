$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '..\..\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create the root .venv first.' }
& $python (Join-Path $PSScriptRoot 'verify.py')
exit $LASTEXITCODE
