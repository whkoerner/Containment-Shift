@echo off
rem Installs SkinTokens (MIT) into an isolated environment under %LOCALAPPDATA%\ContainmentShiftProviders. Needs ~40 GB free. Safe to re-run.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-SkinTokens.ps1"
pause
