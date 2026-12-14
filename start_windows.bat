@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
set PYTHONUTF8=1

echo ============================================================
echo   JUNIOR HIGH MATH ARCADE VOL.2 - Starting Local Server
echo ============================================================

if not exist "app.py" goto :ERR_NO_APP

call :FIND_PYTHON
if defined PY_CMD goto :RUN_APP

echo [INFO] Python 3.10+ was not found on this PC.
echo.
echo Choose how to set up Python 3 automatically:
echo   [1] Download portable Python 3.12 into this folder - no admin needed, ~11MB
echo   [2] Install official Python 3.12 via Windows winget
echo   [3] Cancel and install manually from https://www.python.org/downloads/
echo.
set "SETUP_CHOICE="
set /p SETUP_CHOICE="Enter 1, 2, or 3 [default 1]: "
if "!SETUP_CHOICE!"=="" set "SETUP_CHOICE=1"

if "!SETUP_CHOICE!"=="1" goto :DO_PORTABLE
if "!SETUP_CHOICE!"=="2" goto :DO_WINGET
goto :ERR_NO_PY

:DO_PORTABLE
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_portable_python.ps1"
if errorlevel 1 goto :ERR_NO_PY
call :FIND_PYTHON
if defined PY_CMD goto :RUN_APP
goto :ERR_NO_PY

:DO_WINGET
echo Installing Python 3.12 via winget...
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
echo.
echo [INFO] Installation finished. Please double-click start_windows.bat again!
pause
exit /b 0

:RUN_APP
echo Using Python: !PY_CMD!
chcp 65001 >nul 2>nul
!PY_CMD! "app.py" %*
if errorlevel 1 (
  echo.
  echo [ERROR] App exited with an error. Check the message above.
)
echo.
pause
exit /b 0

:ERR_NO_APP
echo [ERROR] app.py was not found in this folder!
echo Please RIGHT-CLICK the ZIP file and select "Extract All" first,
echo then run start_windows.bat inside the extracted folder.
echo.
pause
exit /b 1

:ERR_NO_PY
echo.
echo [ERROR] Python 3.10+ is not available.
echo Please download Python 3 from https://www.python.org/downloads/
echo IMPORTANT: Check "Add python.exe to PATH" during installation.
echo.
pause
exit /b 1

:FIND_PYTHON
set "PY_CMD="
if exist "%~dp0python_runtime\python.exe" (
  set PY_CMD="%~dp0python_runtime\python.exe"
  goto :EOF
)
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if not errorlevel 1 (
  set "PY_CMD=py -3"
  goto :EOF
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if not errorlevel 1 (
  set "PY_CMD=python"
  goto :EOF
)
python3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if not errorlevel 1 (
  set "PY_CMD=python3"
  goto :EOF
)
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python31*" "C:\Python31*" "C:\Program Files\Python31*") do (
  if exist "%%~D\python.exe" (
    set PY_CMD="%%~D\python.exe"
    goto :EOF
  )
)
for %%P in ("%USERPROFILE%\anaconda3\python.exe" "%USERPROFILE%\miniconda3\python.exe" "%LOCALAPPDATA%\anaconda3\python.exe" "%LOCALAPPDATA%\miniconda3\python.exe") do (
  if exist %%P (
    set PY_CMD=%%P
    goto :EOF
  )
)
goto :EOF
