@echo off
title Fresh job through Studio (runs hidden)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-E2E-Test.ps1"
