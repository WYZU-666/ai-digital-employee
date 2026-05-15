@echo off
chcp 936 >nul
title Install Dependencies

echo ============================================
echo  AI Digital Employee 1.0 - Install Dependencies
echo ============================================
echo.
echo  If venv is intact, you don't need this.
echo  Only use when venv is broken or on a new PC.
echo.

cd /d "%~dp0"

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found!
    echo Please install Python 3.10+: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo Python version:
python --version
echo.

if exist "venv" (
    echo [INFO] venv already exists, skipping creation.
    echo To rebuild, manually delete the venv folder first.
) else (
    echo Creating virtual environment...
    python -m venv venv
    echo [OK] venv created.
)

echo.
echo Installing dependencies (may take 5-10 minutes)...
venv\Scripts\pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

if %errorlevel% equ 0 (
    echo.
    echo ============================================
    echo  [OK] Dependencies installed!
    echo  You can now run the startup script.
    echo ============================================
) else (
    echo.
    echo [ERROR] Installation failed. Check your network.
)

echo.
pause