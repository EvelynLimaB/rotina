$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

git add -A
git -c user.name=Eve -c user.email=eve@pc-eve.local commit -q -m "CI: cache aponta para requirements_test.txt"
git push origin master
Start-Sleep -Seconds 25
gh run list -R EvelynLimaB/rotina --workflow Tests --limit 2
