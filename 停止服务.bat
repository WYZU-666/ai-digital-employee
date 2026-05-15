@echo off
chcp 936 >nul
title Stop AI Digital Employee

echo Stopping AI Digital Employee...
cd /d "%~dp0"

for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8008 "') do (
    taskkill /PID %%a /F >nul 2>&1
)

echo [OK] Service stopped.
timeout /t 2 /nobreak >nul