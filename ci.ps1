$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

git add -A
git -c user.name=Eve -c user.email=eve@pc-eve.local commit -q -m "testes de integracao com HA 2026.8.3 e CI de testes"
git push origin master
Start-Sleep -Seconds 25
gh run list -R EvelynLimaB/rotina --limit 3
