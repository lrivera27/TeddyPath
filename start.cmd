@echo off
cd /d "%~dp0"
set "runtime=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin"
if exist "%runtime%\node.exe" set "PATH=%runtime%;%PATH%"
if not exist node_modules call npm ci || exit /b 1
start "" http://127.0.0.1:47831
node server.js
pause
