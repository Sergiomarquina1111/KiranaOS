@echo off
setlocal
title Kirana OS - Flutter App
cd /d "%~dp0"

echo [1/5] Checking Flutter...
where flutter >nul 2>&1
if errorlevel 1 (
  echo Flutter is not installed. Follow the Windows steps at docs\SETUP_FIREBASE.md and add Flutter to PATH.
  pause
  exit /b 1
)

echo [2/5] Checking Android and iOS folders...
if not exist "android" (
  echo Creating platform folders. This only happens once.
  call flutter create --platforms=android,ios --project-name kirana_os .
)

echo [3/5] Checking settings...
if not exist "assets\.env" (
  copy "assets\.env.example" "assets\.env" >nul
  echo Created assets\.env. Set API_BASE_URL in it, then run this file again.
  pause
  exit /b 0
)
if not exist "lib\firebase_options.dart" (
  echo Firebase is not set up for this app yet.
  echo Follow step 6 in docs\SETUP_FIREBASE.md, then run this file again.
  pause
  exit /b 1
)

echo [4/5] Installing Flutter packages...
call flutter pub get
if errorlevel 1 (
  echo Package install failed.
  pause
  exit /b 1
)

echo [5/5] Starting the app...
call flutter run
pause
