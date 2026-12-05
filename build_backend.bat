@echo off
setlocal
title Kirana OS - Backend Build and Run
cd /d "%~dp0"
set "PY=backend\.venv\Scripts\python.exe"

echo ============================================================
echo  Kirana OS - BACKEND build and run
echo  Best run from: "x64 Native Tools Command Prompt for VS"
echo  The first run takes 15 to 30 minutes. Later runs are fast.
echo  Leave this window open. It is the server.
echo ============================================================
echo.

echo [1/8] Checking Visual Studio C++ build tools...
where cl >nul 2>&1
if not errorlevel 1 goto vs_ok
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" goto vs_missing
set "VSPATH="
for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSPATH=%%i"
if not defined VSPATH goto vs_missing
call "%VSPATH%\VC\Auxiliary\Build\vcvars64.bat" >nul
where cl >nul 2>&1
if errorlevel 1 goto vs_missing
echo Loaded the Visual Studio x64 environment automatically.
goto vs_ok
:vs_missing
echo.
echo The Visual Studio C++ build tools were not found.
echo Run this file from "x64 Native Tools Command Prompt for VS", or install
echo "Desktop development with C++" from Visual Studio Installer, then run again.
pause
exit /b 1
:vs_ok
where cmake >nul 2>&1
if errorlevel 1 echo Note: CMake was not found on PATH. The build will try to fetch its own copy.

echo [2/8] Checking Python 3.10 or newer...
where python >nul 2>&1
if errorlevel 1 goto no_python
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if errorlevel 1 goto no_python
goto python_ok
:no_python
echo Python 3.10 or newer is needed. This is the Python found on your PATH:
python --version
echo If the version above is older than 3.10, or no version shows, install Python 3.10+ from python.org.
echo During install, tick "Add python.exe to PATH". Then run this file again.
pause
exit /b 1
:python_ok

echo [3/8] Checking settings...
if not exist "backend\.env" (
  copy "backend\.env.example" "backend\.env" >nul
  echo Created backend\.env with default settings.
)
if not exist "backend\serviceAccountKey.json" (
  echo WARNING: backend\serviceAccountKey.json is missing.
  echo Login and database features will fail until you add it. See docs\SETUP_FIREBASE.md, step 4.
)

echo [4/8] Setting up the Python environment and packages...
if not exist "%PY%" (
  python -m venv backend\.venv
  if errorlevel 1 (
    echo Could not create the Python environment.
    pause
    exit /b 1
  )
)
"%PY%" -c "import fastapi, uvicorn, firebase_admin, dotenv, pydantic" >nul 2>&1
if not errorlevel 1 (
  echo Backend packages already installed.
  goto packages_ok
)
"%PY%" -m pip install --upgrade pip >nul 2>&1
"%PY%" -m pip install -r backend\requirements.txt
if errorlevel 1 (
  echo Installing backend packages failed. Check your internet connection and run this file again.
  pause
  exit /b 1
)
:packages_ok

echo [5/8] Setting up the local AI engine (llama.cpp)...
"%PY%" -c "import llama_cpp" >nul 2>&1
if not errorlevel 1 goto llama_ok
echo Building llama.cpp with OpenCL, for GPUs without NVIDIA. This takes 5 to 15 minutes.
set "CMAKE_ARGS=-DGGML_OPENCL=ON"
"%PY%" -m pip install llama-cpp-python --no-cache-dir
set "CMAKE_ARGS="
"%PY%" -c "import llama_cpp" >nul 2>&1
if not errorlevel 1 goto llama_ok
echo.
echo The OpenCL build did not work on this PC. Trying the standard CPU build instead.
echo The voice assistant will still work, just slower. See OPENCL_NOTES.txt to enable OpenCL.
echo.
"%PY%" -m pip install llama-cpp-python --no-cache-dir
"%PY%" -c "import llama_cpp" >nul 2>&1
if not errorlevel 1 goto llama_ok
echo.
echo The AI engine could not be installed. The backend still works, but voice commands will not.
echo Check the pip error above, then run this file again from the x64 Native Tools Command Prompt.
echo See OPENCL_NOTES.txt for details.
echo.
:llama_ok

echo [6/8] Downloading the AI model (first run only, about 2 GB)...
"%PY%" backend\scripts\download_model.py
if errorlevel 1 echo The model is not ready yet. Voice commands will show a message until it is.

echo [7/8] Adding sample products (first run only)...
if exist "backend\.seeded" goto seed_done
if not exist "backend\serviceAccountKey.json" goto seed_skip
pushd backend
".venv\Scripts\python.exe" scripts\seed_products.py
popd
if errorlevel 1 goto seed_skip
echo done> "backend\.seeded"
goto seed_done
:seed_skip
echo Sample products were not added. Add the Firebase key, then run this file again.
:seed_done

echo [8/8] Starting the backend at http://localhost:8000
echo API docs: http://localhost:8000/docs
echo Press Ctrl+C to stop.
pushd backend
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
popd

echo.
echo The backend has stopped.
pause
