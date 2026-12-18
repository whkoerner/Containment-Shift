@echo off
title Build Asset Testing Playground (runs hidden)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Unity-Build.ps1" -Name playground -Playground -Kind playground
