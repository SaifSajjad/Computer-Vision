@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo   Restaurant Analysis - setup
echo ============================================
echo.

rem ---- 1. Find Python (install it with winget if it is missing) ----
set "PY="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if defined PY goto have_python

python --version >nul 2>&1
if not errorlevel 1 set "PY=python"
if defined PY goto have_python

echo Python was not found. Installing Python 3.12 with winget...
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
set "PY_EXE=%LocalAppData%\Programs\Python\Python312\python.exe"
if not exist "%PY_EXE%" goto no_python
set PY="%PY_EXE%"

:have_python
echo Using Python:
%PY% --version
echo.

rem ---- 2. Create the virtual environment ----
if exist "venv\Scripts\python.exe" goto have_venv
echo Creating virtual environment in "venv"...
%PY% -m venv venv
if errorlevel 1 goto failed

:have_venv
set "VPY=venv\Scripts\python.exe"

rem Download into this folder instead of the system temp folder, so a full C: drive is not a problem.
set "TMP=%CD%\.setup-tmp"
set "TEMP=%TMP%"
if not exist "%TMP%" mkdir "%TMP%"

"%VPY%" -m pip install --upgrade pip

rem ---- 3. If there is an NVIDIA GPU, install the GPU build of PyTorch ----
nvidia-smi >nul 2>&1
if errorlevel 1 goto install_deps
"%VPY%" -c "import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)" >nul 2>&1
if not errorlevel 1 goto install_deps
echo.
echo NVIDIA GPU found. Installing the GPU build of PyTorch (about 2.6 GB, this takes a while)...
"%VPY%" -m pip install --no-cache-dir --force-reinstall torch torchvision --index-url https://download.pytorch.org/whl/cu126
if errorlevel 1 echo GPU build could not be installed. Continuing with the CPU build.

:install_deps
rem ---- 4. Install everything else ----
echo.
echo Installing dependencies from requirements.txt...
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo.
"%VPY%" -c "import torch, ultralytics, cv2; print('ultralytics', ultralytics.__version__, '| torch', torch.__version__, '| opencv', cv2.__version__); print('GPU available:', torch.cuda.is_available())"
if errorlevel 1 goto failed
rmdir /s /q "%TMP%" >nul 2>&1

echo.
echo ============================================
echo   Setup complete.
echo   Run a part with:  venv\Scripts\python phase_1\01_yolo_basics.py
echo ============================================
pause
exit /b 0

:no_python
echo.
echo Python could not be installed automatically.
echo Install it from https://www.python.org/downloads/ and run setup.bat again.
pause
exit /b 1

:failed
echo.
echo Setup failed. Read the error above, fix it, and run setup.bat again.
pause
exit /b 1
