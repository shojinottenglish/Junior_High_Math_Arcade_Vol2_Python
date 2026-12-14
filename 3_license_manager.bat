@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
set PYTHONUTF8=1

echo ============================================================
echo   JUNIOR HIGH MATH ARCADE VOL.2 - Admin License Manager
echo ============================================================

if not exist "admin_tools\license_manager.py" goto :ERR_NO_FILE

call :FIND_PYTHON
if not defined PY_CMD goto :ERR_NO_PY

chcp 65001 >nul 2>nul
!PY_CMD! "admin_tools\license_manager.py" %*
echo.
pause
exit /b 0

:ERR_NO_FILE
echo [ERROR] admin_tools\license_manager.py not found!
echo Please RIGHT-CLICK the ZIP file and select "Extract All" first.
pause
exit /b 1

:ERR_NO_PY
echo [INFO] Python 3.10+ was not found.
echo Please run start_windows.bat first and choose [1] for portable Python,
echo or install Python 3 from https://www.python.org/downloads/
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
