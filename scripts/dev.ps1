$ErrorActionPreference = 'Stop'
$envf = Join-Path $PSScriptRoot '..\..\tools\env.ps1'; if (Test-Path $envf) { . $envf }
Set-Location (Join-Path $PSScriptRoot '..')

$api = Start-Process -FilePath python -ArgumentList '-m', 'uvicorn', 'copilot.api.app:app', '--port', '8081' -PassThru -NoNewWindow
try {
  Push-Location web
  try { npm run dev } finally { Pop-Location }
} finally {
  if (-not $api.HasExited) { Stop-Process -Id $api.Id -Force }
}
