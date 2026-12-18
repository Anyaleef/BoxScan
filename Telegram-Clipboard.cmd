@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist "bot.py" goto missing
if not exist ".venv\Scripts\python.exe" goto missing
echo Copy only the bot token from BotFather now.
echo Press ENTER to read it once from the Windows clipboard.
echo Do not paste it here. Press Ctrl+C to cancel.
".venv\Scripts\python.exe" -c "import bot,subprocess; input(); token=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command','Get-Clipboard -Raw'],timeout=15).decode('ascii',errors='replace').strip(); bot.getpass.getpass=lambda prompt:token; bot.main()"
pause
exit /b
:missing
echo Place this file beside Telegram.cmd in the extracted BoxScan folder.
echo Run Telegram.cmd once to install dependencies first.
pause
