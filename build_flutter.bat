@echo off
setlocal
title Kirana OS - Flutter App Build and Run
cd /d "%~dp0"

echo ============================================================
echo  Kirana OS - FLUTTER APP build and run
echo  The backend must be running (build_backend.bat) for
echo  sales, stock and voice to work.
echo ============================================================
echo.

echo [1/5] Checking Flutter...
where flutter >nul 2>&1
if errorlevel 1 (
  echo Flutter is not installed. Follow the Flutter steps in docs\SETUP_FIREBASE.md, then run this file again.
  pause
  exit /b 1
)

echo [2/5] Checking the Android platform folder...
if not exist "android\app\src\main\AndroidManifest.xml" (
  echo Creating the Android platform folder. This happens once...
  call flutter create --platforms=android --project-name kirana_os .
)

echo [3/5] Adding Android permissions (camera, microphone, internet)...
where python >nul 2>&1
if errorlevel 1 (
  echo Python was not found. Install it from python.org, then run this file again.
  pause
  exit /b 1
)
python tools\patch_android.py

echo [4/5] Checking settings and Firebase...
if not exist "assets\.env" (
  copy "assets\.env.example" "assets\.env" >nul
  echo Created assets\.env. For a real phone, set API_BASE_URL to your PC's IP address.
)
if not exist "lib\firebase_options.dart" (
  echo.
  echo lib\firebase_options.dart is missing. Copy it from your Firebase setup into the lib folder.
  echo See docs\SETUP_FIREBASE.md, step 6. Then run this file again.
  pause
  exit /b 1
)

echo [5/5] Installing Flutter packages and starting the app...
call flutter pub get
if errorlevel 1 (
  echo Flutter package install failed. Check your internet connection and run this file again.
  pause
  exit /b 1
)
call flutter run

echo.
echo The app has stopped.
pause
