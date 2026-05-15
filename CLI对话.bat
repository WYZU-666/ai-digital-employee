@echo off
chcp 936 >nul
title AI Digital Employee CLI

echo ============================================
echo     AI Digital Employee CLI
echo ============================================
echo.

cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] venv not found!
    echo Please run "一键安装依赖.bat" first.
    pause
    exit /b 1
)

venv\Scripts\python.exe cli.py interactive

pause
