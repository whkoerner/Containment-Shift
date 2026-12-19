@echo off
title Restart Asset Studio and validate approval blockers
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-StudioRestartValidation.ps1" %*
echo.
echo Log: %~dp0reports\studio-restart-validation.txt
echo Details: %~dp0reports\blocker-diagnostic.json
pause
