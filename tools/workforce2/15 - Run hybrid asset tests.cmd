@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-HybridTests.ps1"
timeout /t 5 >nul
