# Reel Maker installer for Windows 10 and 11. Safe to run again: it updates the app and keeps your reels.
param([string]$Dir = "$env:USERPROFILE\ReelMaker", [switch]$Quiet)
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Step($t) { Write-Host "`n  $t" -ForegroundColor Green }
function Finish($code) { if (-not $Quiet) { Write-Host ''; Read-Host '  Press Enter to close' | Out-Null }; exit $code }
function Update-PathNow { $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path }
function Invoke-Tool($exe, [string[]]$list, $fail) {
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'; & $exe @list | Out-Host; $c = $LASTEXITCODE; $ErrorActionPreference = $old
    if ($c) { throw $fail }
}
function Install-Program($id, $name) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw "$name is missing, and the Windows app installer (winget) was not found. Get 'App Installer' from the Microsoft Store, then run this setup again." }
    Invoke-Tool 'winget' @('install', '--id', $id, '-e', '--source', 'winget', '--silent', '--accept-package-agreements', '--accept-source-agreements') "$name could not be installed. Check your internet and run this setup again."
    Update-PathNow
}
function Find-Python {
    foreach ($v in '3.12', '3.11', '3.13') {
        $p = $null
        if (Get-Command py -ErrorAction SilentlyContinue) { $old = $ErrorActionPreference; $ErrorActionPreference = 'SilentlyContinue'; $p = & py "-$v" -c 'import sys;print(sys.executable)' 2>$null; $ErrorActionPreference = $old }
        if ($p -and (Test-Path $p)) { return $p }
        foreach ($d in "$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles) { $q = Join-Path $d ("Python" + $v.Replace('.', '') + "\python.exe"); if (Test-Path $q) { return $q } }
    }
}
function Find-Ffmpeg {
    $c = Get-Command ffmpeg -ErrorAction SilentlyContinue; if ($c) { return $c.Source }
    $g = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages", "$env:ProgramFiles\WinGet\Packages" -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($g) { return $g.FullName }
}

try {
    Write-Host "`n  REEL MAKER SETUP" -ForegroundColor Yellow
    Write-Host '  This takes about 5 to 10 minutes. You need internet and about 3 GB of free space.'
    if (Test-Path "$here\app.zip") { $src = Join-Path $env:TEMP "reelmaker-$PID"; Expand-Archive "$here\app.zip" $src -Force } else { $src = $here }
    if (-not (Test-Path "$src\server.py")) { throw 'The app files are missing. If you opened this from inside a zip, extract the whole zip first.' }

    Step '1 of 5  Copying the app'
    try {
        if ((Invoke-RestMethod 'http://127.0.0.1:8765/api/ping' -TimeoutSec 2).app -eq 'reel-maker') {
            Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like "*$Dir\server.py*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
        }
    } catch { }
    New-Item -ItemType Directory -Force $Dir | Out-Null
    if ((Resolve-Path $src).Path -ne (Resolve-Path $Dir).Path) {
        foreach ($f in 'server.py', 'clips.py', 'trends.py', 'requirements.txt', 'README.md', 'Uninstall.bat') { if (Test-Path "$src\$f") { Copy-Item "$src\$f" $Dir -Force } }
        Copy-Item "$src\static" $Dir -Recurse -Force
        if (-not (Test-Path "$Dir\ideas.txt")) { Copy-Item "$src\ideas.txt" $Dir }
        elseif ((Get-FileHash "$Dir\ideas.txt").Hash -ne (Get-FileHash "$src\ideas.txt").Hash) { Copy-Item "$src\ideas.txt" "$Dir\ideas-new.txt" -Force }
    }

    Step '2 of 5  Python'
    $py = Find-Python; if (-not $py) { Install-Program 'Python.Python.3.12' 'Python'; $py = Find-Python }
    if (-not $py) { throw 'Python was installed but could not be found. Restart the computer and run this setup again.' }
    Write-Host "  Using $py"

    Step '3 of 5  FFmpeg (makes the videos)'
    $ff = Find-Ffmpeg; if (-not $ff) { Install-Program 'Gyan.FFmpeg' 'FFmpeg'; $ff = Find-Ffmpeg }
    if (-not $ff) { throw 'FFmpeg was installed but could not be found. Restart the computer and run this setup again.' }
    [IO.File]::WriteAllText("$Dir\ffmpeg_path.txt", $ff); Write-Host "  Using $ff"

    Step '4 of 5  App parts (this is the longest step)'
    $v = "$Dir\venv\Scripts\python.exe"; $net = 'The app parts could not be downloaded. Check your internet and run this setup again.'
    if (-not (Test-Path $v)) { Invoke-Tool $py @('-m', 'venv', "$Dir\venv") 'The app folder could not be prepared.' }
    Invoke-Tool $v @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-U', 'pip') $net
    Invoke-Tool $v @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-U', '-r', "$Dir\requirements.txt") $net

    Step '5 of 5  Speech recognition (so it can write subtitles)'
    $env:HF_HUB_DISABLE_SYMLINKS_WARNING = '1'
    Invoke-Tool $v @('-c', "from faster_whisper import WhisperModel as M; [M(n, device='cpu', compute_type='int8') for n in ('base.en', 'small.en')]; print('  Ready')") 'The speech files could not be downloaded. Check your internet and run this setup again.'
    Push-Location $Dir
    try { Invoke-Tool $v @('-B', '-c', "import server, clips, trends, cv2, yt_dlp; server.FFMPEG and print('  App check passed')") 'The app did not start correctly. Please run this setup again.' } finally { Pop-Location }

    if (-not $Quiet) {
        $w = New-Object -ComObject WScript.Shell
        foreach ($p in 'Desktop', 'Programs') {
            $k = $w.CreateShortcut((Join-Path ([Environment]::GetFolderPath($p)) 'Reel Maker.lnk')); $k.TargetPath = "$Dir\venv\Scripts\pythonw.exe"; $k.Arguments = "-B `"$Dir\server.py`""
            $k.WorkingDirectory = $Dir; $k.IconLocation = "$Dir\static\icon.ico"; $k.Description = 'Make reels and clips from any video'; $k.Save()
        }
    }
    Write-Host "`n  DONE. Open Reel Maker from the icon on your desktop." -ForegroundColor Yellow
    Write-Host "  Your reels will be saved in $Dir\My Reels"
    Finish 0
} catch {
    Write-Host "`n  Setup stopped: $($_.Exception.Message)" -ForegroundColor Red
    Finish 1
}
