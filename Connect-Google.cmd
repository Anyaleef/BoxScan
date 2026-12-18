@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" goto install
py -3 -m venv .venv || python -m venv .venv || exit /b 1
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto end
".venv\Scripts\python.exe" cloud.py
:end
pause
