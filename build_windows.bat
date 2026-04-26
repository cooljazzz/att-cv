@echo off
REM ============================================================
REM  Attendance Marker - Windows Build Script
REM  This script builds the standalone .exe and Windows installer
REM ============================================================

echo.
echo ============================================================
echo  Attendance Marker - Build Script
echo ============================================================
echo.

REM Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo         Install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

REM Step 1: Install build dependencies
echo [Step 1/4] Installing build dependencies...
echo.
pip install pyinstaller pystray pillow >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Some build dependencies may not have installed correctly.
    echo          Continuing anyway...
)

REM Step 2: Install project dependencies
echo [Step 2/4] Installing project dependencies...
echo.
pip install -r requirements.txt >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Failed to install project dependencies.
    echo         Make sure requirements.txt exists and dlib can be compiled.
    echo.
    echo TIP: If dlib fails, try:
    echo   pip install cmake
    echo   pip install dlib
    echo   pip install face-recognition
    pause
    exit /b 1
)

REM Step 3: Build with PyInstaller
echo [Step 3/4] Building executable with PyInstaller...
echo          This may take several minutes...
echo.
pyinstaller --clean --noconfirm att_cv.spec
if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build failed.
    echo         Check the error messages above.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  PyInstaller build complete!
echo  Output: dist\AttendanceMarker\AttendanceMarker.exe
echo ============================================================

REM Step 4: Check if Inno Setup is available
echo.
echo [Step 4/4] Building Windows installer...
echo.

where iscc >nul 2>&1
if errorlevel 1 (
    echo [INFO] Inno Setup compiler (iscc) not found in PATH.
    echo        To create a Windows installer:
    echo.
    echo   1. Download Inno Setup from: https://jrsoftware.org/isinfo.php
    echo   2. Install it
    echo   3. Open installer.iss in Inno Setup
    echo   4. Click Build ^> Compile
    echo.
    echo   OR add Inno Setup to PATH and re-run this script.
    echo.
    echo   The standalone .exe is already ready at:
    echo   dist\AttendanceMarker\AttendanceMarker.exe
    echo.
    echo   You can run it directly or zip the dist\AttendanceMarker
    echo   folder and share it.
    echo.
    pause
    exit /b 0
)

iscc installer.iss
if errorlevel 1 (
    echo.
    echo [ERROR] Inno Setup compilation failed.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  BUILD COMPLETE!
echo ============================================================
echo.
echo  Standalone exe: dist\AttendanceMarker\AttendanceMarker.exe
echo  Installer:      installer_output\AttendanceMarker_Setup_v1.0.0.exe
echo.
echo  Share the installer .exe with anyone to install on Windows!
echo ============================================================
echo.
pause
