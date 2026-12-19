@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Inspect-Library.ps1"
timeout /t 5 >nul
