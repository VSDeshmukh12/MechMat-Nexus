# MechMat Nexus - start BOTH the backend API and the web frontend (Windows PowerShell).
# Usage, from the project folder:  .\run_app.ps1            (frontend dev server)
#                                  .\run_app.ps1 -Build     (production build + preview)
#                                  .\run_app.ps1 -NoBrowser (do not open the browser)
# If scripts are blocked:          Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
# What it does: opens the API in a NEW PowerShell window (close that window to stop the API), waits until
# http://127.0.0.1:8000/api/health answers, then runs the frontend in THIS window (press Ctrl+C to stop it).
# Run .\run_all.ps1 once first (it creates .venv and the models). Needs Python 3.11+ and Node.js 18+.
param([switch]$Build, [switch]$NoBrowser, [int]$ApiPort = 8000)
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
if (-not (Test-Path ".\.venv\Scripts\Activate.ps1")) { Write-Host "No .venv found. Run .\run_all.ps1 first."; exit 1 }
if (-not (Test-Path ".\models\model_registry.json")) { Write-Host "Models not found. Run .\run_all.ps1 first."; exit 1 }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Write-Host "Node.js not found. Install the LTS version from https://nodejs.org and reopen PowerShell."; exit 1 }
# The frontend is built to call http://127.0.0.1:8000 and the API only accepts browsers from ports 5173/3000, so keep the defaults.
if ($ApiPort -ne 8000) { Write-Host "Note: the frontend expects the API on port 8000. Use -ApiPort only together with .\run_frontend.ps1 -ApiUrl http://127.0.0.1:$ApiPort"; }
$psExe = (Get-Process -Id $PID).Path
$health = "http://127.0.0.1:$ApiPort/api/health"
$alreadyUp = $false
try { Invoke-RestMethod -Uri $health -TimeoutSec 2 | Out-Null; $alreadyUp = $true } catch {}
if ($alreadyUp) {
    Write-Host "An API is already answering on port $ApiPort - reusing it."
} else {
    Write-Host "Starting the API in a new window..."
    Start-Process -FilePath $psExe -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "run_api.ps1"), "-Port", "$ApiPort")
    $ready = $false
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 1
        try { $h = Invoke-RestMethod -Uri $health -TimeoutSec 2; $ready = $true; break } catch {}
    }
    if (-not $ready) { Write-Host "The API did not answer within 90 seconds. Look at the API window for the error message, fix it, then run this script again."; exit 1 }
    Write-Host ("API is up (status: " + $h.status + ").")
}
if (-not $NoBrowser) { Start-Job -ScriptBlock { Start-Sleep -Seconds 6; Start-Process "http://127.0.0.1:5173" } | Out-Null }
Write-Host "Starting the frontend at http://127.0.0.1:5173  (Ctrl+C stops the frontend; close the API window to stop the API)"
$feArgs = @{ ApiUrl = "http://127.0.0.1:$ApiPort" }
if ($Build) { $feArgs["Build"] = $true }
& (Join-Path $PSScriptRoot "run_frontend.ps1") @feArgs
