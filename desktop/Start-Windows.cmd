@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto missing
py -3 -c "import sys,struct; assert sys.version_info >= (3,11) and struct.calcsize('P') == 8" >nul 2>nul
if errorlevel 1 goto missing
py -3 app.py
if errorlevel 1 echo Studio Link exited with an error.
pause
exit /b
:missing
echo Studio Link source preview requires Python 3.11 or newer, 64-bit, with the Windows Python Launcher.
echo Install it from the official website: https://www.python.org/downloads/windows/
echo No admin install, cloud login, or account permission is performed automatically.
pause
exit /b 2
