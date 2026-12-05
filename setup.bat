@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto existing
set "INTERP=py -3.11"
%INTERP% -c "import sys" >nul 2>nul
if errorlevel 1 set "INTERP=py -3.12"
%INTERP% -c "import sys" >nul 2>nul
if errorlevel 1 set "INTERP=python"
%INTERP% -c "import sys,struct; sys.exit(not (sys.version_info[:2] in [(3,11),(3,12)] and struct.calcsize('P')==8))"
if errorlevel 1 goto version
if not exist ".venv\Scripts\python.exe" %INTERP% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
:existing
set "VP=.venv\Scripts\python.exe"
%VP% -c "import sys,struct; sys.exit(not (sys.version_info[:2] in [(3,11),(3,12)] and struct.calcsize('P')==8))"
if errorlevel 1 goto version
%VP% -m pip install --upgrade pip
if errorlevel 1 goto fail
choice /c GC /m "Install GPU build for the RTX 3050 (G) or CPU build (C)"
if errorlevel 2 goto cpu
%VP% -m pip install torch==2.7.1+cu126 torchvision==0.22.1+cu126 --index-url https://download.pytorch.org/whl/cu126
goto check
:cpu
%VP% -m pip install torch==2.7.1+cpu torchvision==0.22.1+cpu --index-url https://download.pytorch.org/whl/cpu
:check
if errorlevel 1 goto fail
%VP% -m pip install -r requirements.txt
if errorlevel 1 goto fail
%VP% -c "import cv2, torch; from ultralytics import YOLO; print('Device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'); YOLO('models/yolo11n-pose.pt')"
if errorlevel 1 goto fail
echo Setup complete. Open start.bat.
pause
exit /b 0
:version
echo Install standard 64-bit Python 3.11 or 3.12 and its Windows launcher, then retry.
:fail
echo Setup did not finish. Review the error above and README.md.
pause
exit /b 1
