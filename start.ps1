$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting Twiggy Genie backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backend = Start-Process -FilePath "$root\backend\.venv\Scripts\python.exe" `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--app-dir", "$root\backend", "--host", "127.0.0.1", "--port", "8000" `
  -PassThru

Start-Sleep -Seconds 2
Write-Host "Starting Twiggy Genie frontend on http://localhost:5173 ..." -ForegroundColor Cyan
Push-Location "$root\frontend"
try {
  npm run dev
} finally {
  Pop-Location
  if ($backend -and -not $backend.HasExited) {
    Stop-Process -Id $backend.Id -Force
  }
}
