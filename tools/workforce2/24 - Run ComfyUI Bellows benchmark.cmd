@echo off
title ComfyUI benchmark (runs hidden)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-ComfyBench.ps1"
