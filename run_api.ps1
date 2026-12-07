# MechMat Nexus - start the backend API (Windows PowerShell).
# Usage, from the project folder:   .\run_api.ps1            (or)   .\run_api.ps1 -Port 8001
# If scripts are blocked:           Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
param([int]$Port = 8000, [string]$BindHost = "127.0.0.1", [switch]$Reload)
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
if (-not (Test-Path ".\.venv\Scripts\Activate.ps1")) {
    Write-Host "No .venv found. Run .\run_all.ps1 first, or: python -m venv .venv ; .\.venv\Scripts\Activate.ps1 ; pip install -r requirements.txt"
    exit 1
}
. .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt --disable-pip-version-check -q
if ($LASTEXITCODE -ne 0) { Write-Host "Package installation failed (see message above)."; exit 1 }
if (-not (Test-Path ".\models\model_registry.json")) {
    Write-Host "Models not found. Run .\run_all.ps1 once (it trains them with the scikit-learn version installed on this PC)."
    exit 1
}
Write-Host ""
Write-Host "MechMat Nexus API  ->  http://${BindHost}:${Port}"
Write-Host "Interactive docs   ->  http://${BindHost}:${Port}/docs"
Write-Host "Health check       ->  http://${BindHost}:${Port}/api/health"
Write-Host "Press Ctrl+C to stop."
$uvArgs = @("-m", "uvicorn", "mmn_api.main:app", "--app-dir", "src", "--host", $BindHost, "--port", "$Port")
if ($Reload) { $uvArgs += "--reload" }
python @uvArgs
