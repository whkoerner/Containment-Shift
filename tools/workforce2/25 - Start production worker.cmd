@echo off
rem Starts the background production worker on the approved queue (same as Start in Asset Studio). Bounded by max_hours in config.json.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start-Workforce.ps1" > "%~dp0reports\start-worker.txt" 2>&1
