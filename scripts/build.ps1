$ErrorActionPreference = 'Stop'
$envf = Join-Path $PSScriptRoot '..\..\tools\env.ps1'; if (Test-Path $envf) { . $envf }
Set-Location (Join-Path $PSScriptRoot '..')
function Run([string]$dir,[scriptblock]$s){ if(Test-Path $dir){ Push-Location $dir; try { & $s } finally { Pop-Location } } }; function Ok { if($LASTEXITCODE){ exit $LASTEXITCODE } }; pip install -e ".[dev]"; Ok; Run web { npm ci; Ok; npm run build; Ok }
if ($LASTEXITCODE) { exit $LASTEXITCODE }
