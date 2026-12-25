$ErrorActionPreference = 'Stop'
$envf = Join-Path $PSScriptRoot '..\..\tools\env.ps1'; if (Test-Path $envf) { . $envf }
Set-Location (Join-Path $PSScriptRoot '..')
function Run([string]$dir,[scriptblock]$s){ if(Test-Path $dir){ Push-Location $dir; try { & $s } finally { Pop-Location } } }; function Ok { if($LASTEXITCODE){ exit $LASTEXITCODE } }; python -m ruff check .; Ok; Run web { npm run lint; Ok }
if ($LASTEXITCODE) { exit $LASTEXITCODE }
