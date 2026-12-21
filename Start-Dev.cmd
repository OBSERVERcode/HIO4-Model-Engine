@echo off
setlocal
cd /d "%~dp0ModelManager"
set "HIO4_MANAGER_DATA=%CD%\userdata"
set "HIO4_STUDIO_DATA=%CD%\userdata"
set "ELECTRON_RUN_AS_NODE="
if not exist "node_modules\.bin\electron.cmd" (
  echo Install the locked dependencies first with npm ci in ModelManager.
  pause
  exit /b 1
)
call npm.cmd run desktop -- %*
exit /b %errorlevel%
