@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where pythonw.exe >nul 2>&1
if not errorlevel 1 (
  start "" pythonw.exe -I -S -B TeddyPath.pyw
  exit /b
)
python.exe -I -S -B TeddyPath.pyw
if errorlevel 1 pause
