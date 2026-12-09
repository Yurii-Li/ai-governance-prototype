@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
title AI Governance - ML Documentation
set "PYTHON="
if exist ".venv\Scripts\python.exe" goto setup
where py >nul 2>&1
if not errorlevel 1 (
    py -3.12 -c "import tkinter" >nul 2>&1
    if not errorlevel 1 set "PYTHON=py -3.12"
)
if defined PYTHON goto create
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -c "import sys,tkinter; assert (3,11) <= sys.version_info[:2] <= (3,14)" >nul 2>&1
    if not errorlevel 1 set "PYTHON=py -3"
)
if defined PYTHON goto create
where python >nul 2>&1
if not errorlevel 1 (
    python -c "import sys,tkinter; assert (3,11) <= sys.version_info[:2] <= (3,14)" >nul 2>&1
    if not errorlevel 1 set "PYTHON=python"
)
if defined PYTHON goto create
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto localpython
where winget >nul 2>&1
if errorlevel 1 goto nopython
echo Installing Python 3.12 with Windows Package Manager...
winget install --id Python.Python.3.12 --exact --scope user --accept-package-agreements --accept-source-agreements --disable-interactivity
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto localpython
if exist "%ProgramFiles%\Python312\python.exe" goto systempython
where py >nul 2>&1
if not errorlevel 1 (
    py -3.12 -c "import tkinter" >nul 2>&1
    if not errorlevel 1 set "PYTHON=py -3.12"
)
if defined PYTHON goto create
goto nopython
:localpython
set PYTHON="%LocalAppData%\Programs\Python\Python312\python.exe"
goto create
:systempython
set PYTHON="%ProgramFiles%\Python312\python.exe"
:create
echo Creating local virtual environment...
%PYTHON% -m venv ".venv"
if errorlevel 1 goto failed
:setup
".venv\Scripts\python.exe" -c "import tkinter,sys; assert (3,11) <= sys.version_info[:2] <= (3,14)" >nul 2>&1
if errorlevel 1 goto badvenv
".venv\Scripts\python.exe" -c "import numpy,sklearn,matplotlib; assert (numpy.__version__,sklearn.__version__,matplotlib.__version__)==('2.3.5','1.8.0','3.10.8')" >nul 2>&1
if not errorlevel 1 goto launch
echo Installing experiment dependencies. Internet access is required on first run.
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if errorlevel 1 (
    echo WARNING: Dependency installation failed. The core app can still run offline.
    echo The ML experiment cannot be regenerated until installation succeeds.
    pause
)
:launch
echo Starting AI Governance...
".venv\Scripts\python.exe" main.py
if errorlevel 1 goto failed
exit /b 0
:badvenv
echo Invalid virtual environment. Delete the .venv folder and run this file again.
pause
exit /b 1
:nopython
echo Python 3.11-3.14 with Tk is required. Automatic installation was not available.
echo Install Python from https://www.python.org/downloads/ or enable winget, then retry.
pause
exit /b 1
:failed
echo Startup failed. Read the error above.
pause
exit /b 1
