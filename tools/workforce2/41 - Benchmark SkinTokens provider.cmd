@echo off
rem Measured SkinTokens runs (peak VRAM / RAM / time / repeatability). Uses the GPU for a few minutes; close other heavy GPU apps first.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-SkinTokensBench.ps1"
pause
