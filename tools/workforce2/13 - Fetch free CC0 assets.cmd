@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Fetch-FreeAssets.ps1"
timeout /t 5 >nul
