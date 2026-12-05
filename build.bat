@echo off
setlocal
title Kirana OS - Build Everything
cd /d "%~dp0"

echo Starting the backend in its own window (build_backend.bat)...
start "Kirana OS Backend" cmd /k ""%~dp0build_backend.bat""

echo Waiting a few seconds for the backend window to start...
timeout /t 8 /nobreak >nul

echo Starting the Flutter app (build_flutter.bat)...
call "%~dp0build_flutter.bat"
