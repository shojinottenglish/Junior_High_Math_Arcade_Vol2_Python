@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
set PYTHONUTF8=1

echo ============================================================
echo   JUNIOR HIGH MATH ARCADE VOL.2 - Build Protected .exe
echo ============================================================

if not exist "admin_tools\build_protected_exe.py" goto :ERR_NO_FILE

call :FIND_PYTHON
if defined PY_CMD goto :CHECK_PYI

echo [INFO] Full Python 3.10+ with pip is required to compile .exe on Windows.
echo.
set "WG_ANS="
set /p WG_ANS="Install official Python 3.12 automatically via Windows winget now? [Y/n]: "
if /i "!WG_ANS!"=="n" goto :ERR_NO_PY
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
echo.
echo [INFO] After Python installation completes, please double-click 4_build_exe_windows.bat again!
pause
exit /b 0

:CHECK_PYI
echo Using Python: !PY_CMD!
echo [Step 1] Checking PyInstaller...
!PY_CMD! -c "import PyInstaller" >nul 2>nul
if not errorlevel 1 goto :DO_BUILD

echo [Step 1] Installing PyInstaller - first run only, requires internet...
!PY_CMD! -m pip install --upgrade pyinstaller
if errorlevel 1 goto :ERR_PIP

:DO_BUILD
echo.
echo [Step 2] Building protected JuniorHighMathArcadeVol2.exe...
chcp 65001 >nul 2>nul
!PY_CMD! "admin_tools\build_protected_exe.py" %*
if errorlevel 1 goto :ERR_BUILD

echo.
echo [DONE] Opening dist_release folder...
if exist "dist_release" explorer "dist_release"
pause
exit /b 0

:ERR_NO_FILE
echo [ERROR] admin_tools\build_protected_exe.py not found!
echo Please RIGHT-CLICK the ZIP file and select "Extract All" first.
pause
exit /b 1

:ERR_NO_PY
echo Please install Python 3.10+ from https://www.python.org/downloads/
echo Check "Add python.exe to PATH" during installation.
pause
exit /b 1

:ERR_PIP
echo [ERROR] Failed to install PyInstaller. Please check internet connection.
pause
exit /b 1

:ERR_BUILD
echo.
echo [ERROR] Build failed. Please review the error log above.
pause
exit /b 1

:FIND_PYTHON
set "PY_CMD="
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
