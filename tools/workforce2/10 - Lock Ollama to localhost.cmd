@echo off
echo Restricting your Ollama (port 11434) to localhost only. Backs up first. Model weights untouched.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Lockdown-Ollama.ps1"
timeout /t 5 >nul
