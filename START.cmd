@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo No project environment found. Creating .venv using Python 3.12.
    py -3.12 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m scripts.launch %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check Python 3.12 and the setup instructions in README.md.
pause
exit /b 1
