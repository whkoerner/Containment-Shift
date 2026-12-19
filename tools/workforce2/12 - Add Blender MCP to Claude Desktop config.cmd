@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Configure-ClaudeBlenderMcp.ps1"
timeout /t 5 >nul
