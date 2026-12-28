<#
.SYNOPSIS
    Starts both the FastAPI Backend and Next.js Frontend concurrently.
.EXAMPLE
    .\start-project.ps1
#>

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Backend virtual environment not found at $VenvPython. Run 'cd backend; python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt' first."
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Error "Frontend node_modules not found. Run 'cd frontend; npm install' first."
    exit 1
}

Write-Host "==================================================" -ForegroundColor White
Write-Host "  Multi-Cloud Cost Optimizer - Unified Launcher   " -ForegroundColor White
Write-Host "==================================================" -ForegroundColor White
Write-Host "Backend API  : http://localhost:8000"
Write-Host "OpenAPI Docs : http://localhost:8000/docs"
Write-Host "Frontend UI  : http://localhost:3000"
Write-Host "Press Ctrl+C to stop both servers."
Write-Host "--------------------------------------------------"

$backendProc = $null
$frontendProc = $null

try {
    # Start FastAPI Backend
    $backendProc = Start-Process -FilePath $VenvPython `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000" `
        -WorkingDirectory $BackendDir `
        -NoNewWindow `
        -PassThru

    # Start Next.js Frontend
    $frontendProc = Start-Process -FilePath "npm.cmd" `
        -ArgumentList "run", "dev" `
        -WorkingDirectory $FrontendDir `
        -NoNewWindow `
        -PassThru

    Write-Host "Started Backend (PID $($backendProc.Id)) and Frontend (PID $($frontendProc.Id))."

    # Keep script alive until either process exits or user hits Ctrl+C
    while (-not $backendProc.HasExited -and -not $frontendProc.HasExited) {
        Start-Sleep -Seconds 1
    }
}
finally {
    Write-Host "`nStopping servers..."
    if ($backendProc -and -not $backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
    if ($frontendProc -and -not $frontendProc.HasExited) {
        # Kill npm and any child node processes on Windows
        cmd.exe /c "taskkill /PID $($frontendProc.Id) /T /F >nul 2>&1"
    }
    Write-Host "All services stopped cleanly."
}
