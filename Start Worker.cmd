@echo off
setlocal DisableDelayedExpansion
if not exist "%APPDATA%\SubAssist Sync\installed.flag" goto missing
"%APPDATA%\SubAssist Sync\venv\Scripts\python.exe" -B -u "%APPDATA%\SubAssist Sync\windows_worker.py"
set "result=%errorlevel%"
pause
exit /b %result%
:missing
echo Run Install.cmd successfully before starting the worker.
pause
exit /b 1
