@echo off
cd /d "%~dp0"
set PY=
where py 1>"%TEMP%\zipcart_check.txt" 2>&1 && set PY=py
if not defined PY where python 1>"%TEMP%\zipcart_check.txt" 2>&1 && set PY=python
if not defined PY (
  echo.
  echo Python is not installed, or Windows cannot find it.
  echo 1. Install it from https://www.python.org/downloads/
  echo 2. On the first install screen, tick "Add python.exe to PATH"
  echo 3. Close this window and double-click start_windows.bat again
  echo.
  pause
  exit /b
)
echo Installing (first time only takes a few minutes)...
%PY% -m pip install -r requirements.txt --quiet
echo Starting Zipcart sandbox. Your browser will open. Close this window to stop it.
%PY% -m streamlit run app.py
pause
