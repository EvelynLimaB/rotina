$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

git add -A
git -c user.name=Eve -c user.email=eve@pc-eve.local commit -q -m "validacao: issue_tracker, workflow HACS+hassfest, versao 0.1.1"
git tag -a v0.1.1 -m "correcoes de validacao"
git push origin master
git push origin v0.1.1
gh release create v0.1.1 --title "v0.1.1" --notes "Correcoes de validacao: issue_tracker no manifest, workflow HACS + hassfest."
Write-Host "== runs"
Start-Sleep -Seconds 20
gh run list --limit 3
