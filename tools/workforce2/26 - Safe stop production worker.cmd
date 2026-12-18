@echo off
rem Safe stop: the worker finishes its current step and exits.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c=Get-Content \"%~dp0config.json\" -Raw | ConvertFrom-Json; New-Item -ItemType File -Force -Path (Join-Path $c.workspace \"control\STOP\") | Out-Null"
