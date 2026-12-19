@echo off
powershell.exe -NoProfile -File "%~dp0Build-Field.ps1"
if errorlevel 1 pause
