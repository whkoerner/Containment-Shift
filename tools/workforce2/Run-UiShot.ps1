# Detached automated UI screenshots via Edge headless. Output: reports\screenshots\*.png, reports\uishot.json, reports\uishot.log
param([switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force (Join-Path $root 'reports') | Out-Null
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
$py = (Get-Command python).Source
& $py (Join-Path $root 'app\uishot.py') *> (Join-Path $root 'reports\uishot.log')
