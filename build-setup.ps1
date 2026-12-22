# Makes dist\ReelMaker-Setup.zip from the files in this folder.
$ErrorActionPreference = 'Stop'; $root = Split-Path -Parent $MyInvocation.MyCommand.Path; $dist = "$root\dist"; $work = Join-Path $env:TEMP "rm-build-$PID"
New-Item -ItemType Directory -Force $dist, "$work\ReelMaker-Setup" | Out-Null
foreach ($f in 'server.py', 'clips.py', 'trends.py', 'ideas.txt', 'requirements.txt', 'README.md', 'Install.bat', 'Uninstall.bat', 'install.ps1') { Copy-Item "$root\$f" "$work\ReelMaker-Setup" }
Copy-Item "$root\static" "$work\ReelMaker-Setup" -Recurse
Compress-Archive "$work\ReelMaker-Setup" "$dist\ReelMaker-Setup.zip" -Force
Remove-Item $work -Recurse -Force
Get-ChildItem $dist | Select-Object Name, Length
