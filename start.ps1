# Starts Rihla and opens it at http://localhost:8050
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) {
    python -m venv .venv
    .\.venv\Scripts\pip install -r requirements.txt
}
Start-Process "http://localhost:8050"
.\.venv\Scripts\python -m uvicorn app.main:app --port 8050
