@echo off
chcp 936 >nul
title AI Digital Employee 1.0

echo ============================================
echo     Aiwei Aviation AI Digital Employee 1.0
echo     Starting, please wait...
echo ============================================
echo.

cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] venv not found!
    echo Please run "install.bat" first.
    pause
    exit /b 1
)

if not exist "main.py" (
    echo [ERROR] main.py not found!
    pause
    exit /b 1
)

echo Starting server...
start /B "" venv\Scripts\python.exe main.py > server.log 2>&1

timeout /t 5 /nobreak >nul

echo.
echo ============================================
echo  [OK] Server started!
echo.
echo  Homepage:    http://localhost:8008
echo  Admin:       http://localhost:8008/static/admin.html
echo  Feedback:    http://localhost:8008/static/feedback.html
echo ============================================
echo.
echo  Tip: Closing this window won't stop the server.
echo  To stop: run "stop.bat"
echo.

start http://localhost:8008

echo Press any key to close this window...
pause >nul