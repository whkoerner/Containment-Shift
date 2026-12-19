@echo off
title Rebuild Unity playground through Studio and screenshot it
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-PlaygroundValidation.ps1"
echo.
echo Log: %~dp0reports\playground-validation.txt
pause
