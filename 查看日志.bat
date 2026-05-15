@echo off
chcp 936 >nul
title View Logs

cd /d "%~dp0"
echo ============================================
echo  AI Digital Employee - Logs (Ctrl+C to exit)
echo ============================================
echo.
type server.log 2>nul
echo.
echo --- Live Output ---
powershell -Command "Get-Content server.log -Wait -Tail 20" 2>nul
pause