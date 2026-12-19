@echo off
title Stop local developer
if not exist "%~dp0devstudio-work" mkdir "%~dp0devstudio-work"
echo stop> "%~dp0devstudio-work\STOP"
echo The local developer stops after its current step and then writes reports\devstudio-morning.md
timeout /t 8
