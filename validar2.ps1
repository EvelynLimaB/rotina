$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

git add -A
git -c user.name=Eve -c user.email=eve@pc-eve.local commit -q -m "hassfest: manifest ordenado, services.yaml, CONFIG_SCHEMA"
git tag -a v0.1.2 -m "correcoes de hassfest"
git push origin master
git push origin v0.1.2
gh release create v0.1.2 --title "v0.1.2" --notes "Correcoes de hassfest: manifest ordenado, services.yaml e CONFIG_SCHEMA."
Start-Sleep -Seconds 25
gh run list -R EvelynLimaB/rotina --limit 3
