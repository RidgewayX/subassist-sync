@echo off
setlocal DisableDelayedExpansion
py -3.12 "%~dp0installer\windows.py" uninstall
set "result=%errorlevel%"
pause
exit /b %result%
