@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-AssetStudio.ps1"
timeout /t 10
