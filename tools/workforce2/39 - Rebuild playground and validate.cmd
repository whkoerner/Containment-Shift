@echo off
title Rebuild playground then validate it (runs hidden)
start "" /min powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "& '%~dp0Unity-Build.ps1' -Name playground -Playground -Kind playground -Inner; & '%~dp0Run-PlaygroundShots.ps1' -Inner"
