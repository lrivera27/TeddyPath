@echo off
setlocal
cd /d "%~dp0" || exit /b 1
node -e "const [major,minor]=process.versions.node.split('.').map(Number);process.exit(major>18 || (major===18 && minor>=15) ? 0 : 1)" >nul 2>&1
if errorlevel 1 (
  echo TeddyPath requires Node.js 18.15 or newer on PATH or beside start.cmd.
  pause
  exit /b 1
)
if not exist node_modules (
  call npm ci
  if errorlevel 1 (
    echo First launch needs npm and access to the dependencies.
    pause
    exit /b 1
  )
)
start "" http://127.0.0.1:47831
node server.js
pause
