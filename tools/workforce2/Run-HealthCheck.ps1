# Detached local health check (real probes). Output: reports\healthcheck.json and reports\healthcheck.log
param([switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force (Join-Path $root 'reports') | Out-Null
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
$py = (Get-Command python).Source
& $py (Join-Path $root 'app\healthcheck.py') --config (Join-Path $root 'config.json') --out (Join-Path $root 'reports\healthcheck.json') --gpu-probe *> (Join-Path $root 'reports\healthcheck.log')
