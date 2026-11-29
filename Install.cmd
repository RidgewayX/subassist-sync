@echo off
setlocal DisableDelayedExpansion
py -3.12 -c "import struct,sys; sys.exit(struct.calcsize('P') != 8)" >nul 2>&1
if errorlevel 1 goto python_missing
if "%~1"=="" goto default
py -3.12 "%~dp0installer\windows.py" install --ffmpeg "%~1"
goto finish
:default
py -3.12 "%~dp0installer\windows.py" install
:finish
set "result=%errorlevel%"
if not "%result%"=="0" echo Setup failed. The exact error and setup log path are shown above.
if not "%result%"=="0" echo Setup logs: "%APPDATA%\SubAssist Sync\setup-logs"
if not "%result%"=="0" echo Help: "%~dp0docs\WINDOWS.md"
pause
exit /b %result%
:python_missing
echo 64-bit Python 3.12 could not be launched. Install it with the py launcher from:
echo https://www.python.org/downloads/windows/
echo Then reopen Install.cmd. No plugin installation was attempted.
pause
exit /b 1
