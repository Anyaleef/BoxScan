@echo off
@cd /d "%~dp0" || exit /b 1
@".venv\Scripts\python.exe" bot.py
@pause
