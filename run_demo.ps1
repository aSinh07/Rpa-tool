# One-Click Windows PowerShell Launcher for ServiceNow-RPA Live Demo
$ErrorActionPreference = "Stop"

Write-Host "=== Setting up ServiceNow <-> RPA Integration Live PoC ===" -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example" -ForegroundColor Green
}

if (-not (Test-Path ".venv")) {
    Write-Host "Creating Python virtual environment (.venv)..." -ForegroundColor Yellow
    python -m venv .venv
}

.\.venv\Scripts\Activate.ps1

Write-Host "Installing Python dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt

Write-Host "Ensuring Playwright Chromium browser is installed..." -ForegroundColor Yellow
playwright install chromium

Write-Host "Launching Live PoC Servers..." -ForegroundColor Green
python start_all.py
