@echo off
setlocal
cd /d %~dp0

where py >nul 2>&1
if errorlevel 1 (
  echo Python launcher not found. Install Python 3.11 or 3.12 from python.org.
  pause
  exit /b 1
)

py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 (
  set PY=py -3.12
) else (
  py -3.11 -c "import sys" >nul 2>&1
  if not errorlevel 1 (
    set PY=py -3.11
  ) else (
    echo Python 3.11 or 3.12 is required. MediaPipe may not support Python 3.13.
    pause
    exit /b 1
  )
)

%PY% -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
python setup_models.py
if errorlevel 1 (
  echo.
  echo Model download failed. Check your internet connection and run install_windows.bat again.
  pause
  exit /b 1
)

echo.
echo Installation complete. Run run_windows.bat
pause
