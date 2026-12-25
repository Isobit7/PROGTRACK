$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path "frontend/dist/index.html")) {
    Push-Location frontend
    try {
        npm ci
        if ($LASTEXITCODE) { throw "Dependency installation failed" }
        npm run build
        if ($LASTEXITCODE) { throw "Build failed" }
    } finally { Pop-Location }
}

$py = $null
if ($env:PROGTRACK_PYTHON -and (Test-Path $env:PROGTRACK_PYTHON)) {
    $py = $env:PROGTRACK_PYTHON
} elseif (Test-Path ".venv/Scripts/python.exe") {
    $py = ".venv/Scripts/python.exe"
} elseif (Get-Command conda -ErrorAction SilentlyContinue) {
    $found = (conda run -n ml python -c "import sys; print(sys.executable)" 2>$null | Select-Object -Last 1).Trim()
    if ($found -and (Test-Path $found)) { $py = $found }
}
if (-not $py -and (Test-Path "C:\Dev\envs\conda\ml\python.exe")) {
    $py = "C:\Dev\envs\conda\ml\python.exe"
}
if (-not $py) {
    $py = "python"
}

Write-Host "Using Python: $py"
& $py launch.py
