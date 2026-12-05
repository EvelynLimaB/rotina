$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

git add -A
git -c user.name=Eve -c user.email=eve@pc-eve.local commit -q -m "brand: icone e logo locais para a validacao do HACS"
git tag -a v0.1.3 -m "brand assets"
git push origin master
git push origin v0.1.3
gh release create v0.1.3 --title "v0.1.3" --notes "Brand assets locais (icon.png e logo.png) para a validacao do HACS."
Start-Sleep -Seconds 25
gh run list -R EvelynLimaB/rotina --limit 2
