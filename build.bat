@echo off
setlocal
title Kirana OS - Backend
cd /d "%~dp0backend"

echo [1/4] Checking Python...
where python >nul 2>&1
if errorlevel 1 (
  echo Python is not installed. Get Python 3.11 or newer from python.org.
  echo During install, tick "Add python.exe to PATH", then run this file again.
  pause
  exit /b 1
)

echo [2/4] Checking configuration...
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo Created backend\.env. Open it, check the settings, then run this file again.
  echo Also put your serviceAccountKey.json in the backend folder. See docs\SETUP_FIREBASE.md
  pause
  exit /b 0
)
if not exist "serviceAccountKey.json" (
  echo WARNING: serviceAccountKey.json is missing in the backend folder.
  echo The server will start, but Firebase features will fail until you add it.
)

echo [3/4] Checking virtual environment and packages...
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  python -m venv .venv
  if errorlevel 1 (
    echo Could not create the virtual environment.
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, firebase_admin, dotenv, pydantic" >nul 2>&1
if errorlevel 1 (
  echo Installing packages. First run only, this can take a few minutes...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Package install failed. Check your internet connection and try again.
    pause
    exit /b 1
  )
) else (
  echo Packages already installed, skipping.
)

echo [4/4] Starting backend at http://localhost:8000
echo API docs: http://localhost:8000/docs
echo Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
pause
