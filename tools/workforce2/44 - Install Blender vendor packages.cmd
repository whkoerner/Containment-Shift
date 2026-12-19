@echo off
title Install Blender vendor packages (hash-verified)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-Vendor.ps1" %*
echo.
echo Log: %~dp0reports\vendor-install.txt   Check: %~dp0reports\vendor-check.json
pause
