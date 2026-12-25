$ErrorActionPreference = 'Stop'
$envf = Join-Path $PSScriptRoot '..\..\tools\env.ps1'; if (Test-Path $envf) { . $envf }
Set-Location (Join-Path $PSScriptRoot '..')
function Run([string]$dir,[scriptblock]$s){ if(Test-Path $dir){ Push-Location $dir; try { & $s } finally { Pop-Location } } }; function Ok { if($LASTEXITCODE){ exit $LASTEXITCODE } }; python -m pytest; Ok; Run web { npm test; Ok }
if ($LASTEXITCODE) { exit $LASTEXITCODE }
