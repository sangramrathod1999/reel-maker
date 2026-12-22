@echo off
title Remove Reel Maker
echo This removes the Reel Maker icons and its program parts. Your reels in "My Reels" are kept.
set /p a=Type YES to continue:
if /i not "%a%"=="YES" exit /b
powershell -NoProfile -Command "foreach($p in 'Desktop','Programs'){$f=Join-Path ([Environment]::GetFolderPath($p)) 'Reel Maker.lnk'; if(Test-Path $f){Remove-Item $f}}"
if exist "%~dp0venv" rmdir /s /q "%~dp0venv"
echo Done. You can delete this folder after saving your reels.
pause
