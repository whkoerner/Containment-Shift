# Default: SAFE STOP (finish current step, then exit). -Emergency: kill the worker and its Blender children immediately.
param([switch]$Emergency, [switch]$Pause, [switch]$Resume)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$ws = (Get-Content (Join-Path $root 'config.json') -Raw | ConvertFrom-Json).workspace
$ctl = Join-Path $ws 'control'; New-Item -ItemType Directory -Force -Path $ctl | Out-Null
if ($Pause)  { New-Item -ItemType File -Force -Path (Join-Path $ctl 'PAUSE') | Out-Null; Write-Host 'Paused (worker waits between steps).'; exit }
if ($Resume) { Remove-Item (Join-Path $ctl 'PAUSE') -ErrorAction SilentlyContinue; Write-Host 'Resumed.'; exit }
if (-not $Emergency) { New-Item -ItemType File -Force -Path (Join-Path $ctl 'STOP') | Out-Null; Write-Host 'Safe stop requested.'; exit }
$pidf = Join-Path $ctl 'worker.pid'
if (Test-Path $pidf) {
  $wp = [int](Get-Content $pidf)
  Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $wp } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }  # its Blender children only
  Stop-Process -Id $wp -Force -ErrorAction SilentlyContinue; Remove-Item $pidf -ErrorAction SilentlyContinue
  Write-Host "Emergency stop: worker $wp and its child processes killed (tasks resume as pending on next start)."
} else { Write-Host 'No worker.pid found.' }
