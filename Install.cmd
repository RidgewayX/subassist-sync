@echo off
setlocal DisableDelayedExpansion
if "%~1"=="" goto default
py -3.12 "%~dp0installer\windows.py" install --ffmpeg "%~1"
goto finish
:default
py -3.12 "%~dp0installer\windows.py" install
:finish
set "result=%errorlevel%"
if not "%result%"=="0" echo Setup failed. See the message above and docs\WINDOWS.md.
pause
exit /b %result%
