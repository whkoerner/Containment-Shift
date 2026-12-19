@echo off
rem Stops ONLY the ComfyUI process the workforce started (e.g. a generation hung after the laptop slept). The worker retries the attempt and restarts ComfyUI.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Stop-ComfyUI.ps1" > "%~dp0reports\stop-comfyui.txt" 2>&1
