$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path "frontend\dist\index.html")) {
    Push-Location "frontend"
    npm run build
    Pop-Location
}

$py = "C:\Dev\envs\conda\ml\python.exe"
if (-not (Test-Path $py)) {
    $py = "python"
}

Write-Host "Starting PROGTRACK Web App on http://127.0.0.1:8000 ..."
& $py -m uvicorn backend.server:app --host 127.0.0.1 --port 8000
