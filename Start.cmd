@echo off
setlocal DisableDelayedExpansion
set "PROGRAM=scan.py"
if /i "%~1"=="--bot" set "PROGRAM=bot.py"
cd /d "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -m venv .venv
if errorlevel 1 goto failed
goto deps
:python
python -m venv .venv
if errorlevel 1 goto failed
:deps
".venv\Scripts\python.exe" -c "import PIL, zxingcpp" 2>nul
if not errorlevel 1 goto ocr
echo Installing Pillow and zxing-cpp in the local virtual environment...
".venv\Scripts\python.exe" -m pip install --only-binary=:all: "Pillow>=11" "zxing-cpp>=2.3"
if errorlevel 1 goto failed
:ocr
".venv\Scripts\python.exe" -c "import rapidocr_onnxruntime" 2>nul
if not errorlevel 1 goto run
echo Installing local OCR support. First run only, about 100 MB...
".venv\Scripts\python.exe" -m pip install --only-binary=:all: "rapidocr-onnxruntime==1.2.3"
if errorlevel 1 echo Optional OCR unavailable. Continuing with Ollama and barcodes.
:run
if /i "%PROGRAM%"=="scan.py" goto launch
".venv\Scripts\python.exe" -c "import xlsxwriter" 2>nul
if not errorlevel 1 goto launch
".venv\Scripts\python.exe" -m pip install --only-binary=:all: XlsxWriter
if errorlevel 1 goto failed
:launch
".venv\Scripts\python.exe" %PROGRAM% %*
if errorlevel 1 goto scanfailed
pause
exit /b 0
:scanfailed
echo Scan failed. Review the message above.
pause
exit /b 1
:failed
echo Setup failed. Check Python 3.11-3.13 x64 and first-run internet access.
pause
exit /b 1
