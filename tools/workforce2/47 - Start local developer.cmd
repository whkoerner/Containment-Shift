@echo off
title Start local developer (overnight)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0devstudio\Start-DevStudio.ps1"
echo Running in the background. Morning report: %~dp0reports\devstudio-morning.md
timeout /t 8
