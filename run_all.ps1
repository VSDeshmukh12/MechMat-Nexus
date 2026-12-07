# MechMat Nexus - set up Python, rebuild data/models/reports and run all backend checks (Windows PowerShell).
# Usage (from the project folder):  powershell -ExecutionPolicy Bypass -File .\run_all.ps1
# Takes about 2-4 minutes. It stops at the first failing step. After it succeeds, start the app with .\run_app.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
function Step([string]$Label, [scriptblock]$Cmd) {
    Write-Host ""; Write-Host ">>> $Label"
    & $Cmd
    if ($LASTEXITCODE -ne 0) { Write-Host "FAILED at step: $Label (exit code $LASTEXITCODE). Fix the message above and run again."; exit 1 }
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Host "Python not found. Install Python 3.11+ from https://www.python.org (tick 'Add python.exe to PATH') and reopen PowerShell."; exit 1 }
if (-not (Test-Path .venv)) { Step "Create virtual environment" { python -m venv .venv } }
. .\.venv\Scripts\Activate.ps1
Step "Upgrade pip"                   { python -m pip install --upgrade pip }
Step "Install pinned packages"       { python -m pip install -r requirements.txt }
Step "Clean dataset"                 { python scripts\02_clean_dataset.py }
Step "Train models"                  { python scripts\03_train_models.py }
Step "Make plots"                    { python scripts\04_make_plots.py }
Step "Write reports"                 { python scripts\06_write_reports.py }
Step "Verify data and models (30 checks)" { python scripts\05_verify.py }
Step "Run backend tests (114)"       { python -m unittest discover -s tests }
Step "Sample recommendations"        { python scripts\07_sample_recommendations.py }
Write-Host ""
Write-Host "Done. Start the whole application with:  .\run_app.ps1"
Write-Host "(or the API alone with .\run_api.ps1 and the frontend alone with .\run_frontend.ps1)"
