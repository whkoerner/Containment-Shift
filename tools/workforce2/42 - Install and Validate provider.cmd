@echo off
rem Install and Validate Provider (SkinTokens): installs if needed, then runs acceptance gates 1-6 and stops at the first real failure.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Run-ProviderValidate.ps1" -Provider skintokens
