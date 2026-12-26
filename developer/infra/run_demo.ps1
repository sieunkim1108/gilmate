# Run the local prototype from any working directory.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Push-Location -LiteralPath $repo
try {
    $env:GILMATE_MODE = 'synthetic'
    $env:GILMATE_ENV = 'development'
    python -m uvicorn developer.backend.app:app --host 127.0.0.1 --port 8000 --no-access-log
} finally {
    Pop-Location
}
