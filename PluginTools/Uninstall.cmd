@echo off
setlocal
set "HIO4_SETUP_LANG=en"
set "script=%~dp0ModelPlugin.ps1"
if not exist "%script%" set "script=%~dp0ModelManager\kernel\ModelPlugin.ps1"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy RemoteSigned -File "%script%" -Action uninstall %*
set "rc=%errorlevel%"
if "%~1"=="" pause
exit /b %rc%
