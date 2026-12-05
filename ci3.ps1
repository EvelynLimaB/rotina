$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

git add -A
git -c user.name=Eve -c user.email=eve@pc-eve.local commit -q -m "CI: python 3.14 (exigido pelo harness do HA 2026.8)"
git push origin master
Start-Sleep -Seconds 20
$id = gh run list -R EvelynLimaB/rotina --workflow Tests --limit 1 --json databaseId -q ".[0].databaseId"
Write-Host "run $id"
gh run watch $id -R EvelynLimaB/rotina --exit-status --interval 20
