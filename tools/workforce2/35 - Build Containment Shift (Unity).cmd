@echo off
title Unity build of Containment Shift (runs hidden)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Unity-Build.ps1" %*
