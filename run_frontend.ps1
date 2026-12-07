# MechMat Nexus - start the web frontend (Windows PowerShell). Needs Node.js 18+ (https://nodejs.org).
# Usage, from the project folder:   .\run_frontend.ps1            (dev server, port 5173)
#                                   .\run_frontend.ps1 -Build     (type-check + production build + preview on 5173)
# Start the API first in another window:  .\run_api.ps1
# The API allows browser requests only from ports 5173 and 3000, so the port is fixed (--strictPort).
param([switch]$Build, [string]$ApiUrl = "http://127.0.0.1:8000")
$ErrorActionPreference = "Stop"
Set-Location -Path (Join-Path $PSScriptRoot "frontend")
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Write-Host "Node.js not found. Install the LTS version from https://nodejs.org and reopen PowerShell."; exit 1 }
Write-Host ("Node " + (node --version) + " / npm " + (npm --version))
if (-not (Test-Path ".\node_modules")) { Write-Host "Installing packages (first run only)..."; npm ci; if ($LASTEXITCODE -ne 0) { Write-Host "npm ci failed (see message above)."; exit 1 } }
$env:VITE_API_BASE_URL = $ApiUrl
Write-Host "Frontend -> http://127.0.0.1:5173    (API expected at $ApiUrl)"
if ($Build) { npm run build; if ($LASTEXITCODE -ne 0) { exit 1 }; npm run preview } else { npm run dev }
