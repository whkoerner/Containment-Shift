@echo off
title Playground unattended screenshots (runs hidden)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-PlaygroundShots.ps1"
