@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" goto missing
".venv\Scripts\python.exe" -I update_boxscan.py
if errorlevel 1 goto failed
:run
".venv\Scripts\python.exe" -c "import PIL,zxingcpp,xlsxwriter,google_auth_oauthlib" 2>nul
if errorlevel 1 goto install
:launch
echo BoxScan 1.7
if /i "%~1"=="--google" goto google
if /i "%~1"=="--local" goto local
".venv\Scripts\python.exe" bot.py %*
if errorlevel 1 goto end
exit /b 0
:google
".venv\Scripts\python.exe" cloud.py
goto end
:local
".venv\Scripts\python.exe" scan.py
goto end
:missing
py -3 -m venv .venv || python -m venv .venv || goto failed
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -I update_boxscan.py
if errorlevel 1 goto failed
goto launch
:failed
echo Setup or update failed. Check the messages above.
:end
pause
