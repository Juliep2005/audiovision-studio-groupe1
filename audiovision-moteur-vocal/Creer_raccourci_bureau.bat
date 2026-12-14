@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$bureau = [Environment]::GetFolderPath('Desktop');" ^
  "$lien = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $bureau 'AudioVision Studio.lnk'));" ^
  "$lien.TargetPath = (Join-Path (Get-Location) 'Lancer_AudioVision.bat');" ^
  "$lien.WorkingDirectory = (Get-Location).Path;" ^
  "$lien.IconLocation = \"$env:SystemRoot\System32\SHELL32.dll,168\";" ^
  "$lien.WindowStyle = 7;" ^
  "$lien.Description = 'AudioVision Studio - Moteur vocal';" ^
  "$lien.Save()"
if errorlevel 1 (
    echo Le raccourci n'a pas pu être créé.
) else (
    echo Raccourci "AudioVision Studio" créé sur le bureau.
)
pause
