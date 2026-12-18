@echo off
rem Containment Shift - Asset Studio. Starts the local app (no console window) and opens its window.
rem Closing the window never stops a running production worker.
set "PYW="
for /f "delims=" %%P in ('powershell -NoProfile -Command "(Get-Command python -ErrorAction SilentlyContinue).Source"') do set "PYW=%%~dpPpythonw.exe"
if not exist "%PYW%" (
  echo Python was not found. Install Python 3.10+ from python.org, then run "Install Asset Studio.cmd".
  pause
  exit /b 1
)
start "" "%PYW%" "%~dp0studio\server.py"
