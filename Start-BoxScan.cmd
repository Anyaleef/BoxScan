@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" goto missing
".venv\Scripts\python.exe" -I update_boxscan.py
if errorlevel 1 goto failed
call "%~dp0Telegram-Clipboard.cmd"
exit /b
:missing
echo Place this launcher in the same folder as the working BoxScan 1.5 bot and .venv.
:failed
pause
exit /b 1
