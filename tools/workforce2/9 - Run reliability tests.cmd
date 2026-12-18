@echo off
echo Running Workforce 2.0 reliability tests (real processes, localhost only). Takes ~20-30 min. Do not close.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-ReliabilityTests.ps1"
