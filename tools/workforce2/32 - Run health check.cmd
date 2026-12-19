@echo off
title Health check (runs hidden)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-HealthCheck.ps1"
