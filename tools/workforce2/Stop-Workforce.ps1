# Default: SAFE STOP (finish current step, then exit). -Pause/-Resume. -Emergency: kill ONLY the worker and its direct child processes (its Blender runs).
# -StopOllama also stops the PRIVATE Ollama this workforce started (by recorded PID). Never touches other Blender/Ollama/Unity processes.
param([string]$Config, [switch]$Emergency, [switch]$Pause, [switch]$Resume, [switch]$StopOllama)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Config) { $Config = Join-Path $root 'config.json' }
$ws = (Get-Content $Config -Raw | ConvertFrom-Json).workspace
$ctl = Join-Path $ws 'control'; New-Item -ItemType Directory -Force -Path $ctl | Out-Null
if ($Pause)  { New-Item -ItemType File -Force -Path (Join-Path $ctl 'PAUSE') | Out-Null; Write-Host 'Paused.'; exit }
if ($Resume) { Remove-Item (Join-Path $ctl 'PAUSE') -ErrorAction SilentlyContinue; Write-Host 'Resumed.'; exit }
if ($StopOllama) {
  $of = Join-Path $ctl 'ollama.pid'
  if (Test-Path $of) { $op = [int](Get-Content $of); $pr = Get-Process -Id $op -ErrorAction SilentlyContinue; if ($pr -and $pr.ProcessName -like 'ollama*') { Stop-Process -Id $op -Force; Write-Host "Stopped private Ollama $op" }; Remove-Item $of -ErrorAction SilentlyContinue }
  exit
}
if (-not $Emergency) { New-Item -ItemType File -Force -Path (Join-Path $ctl 'STOP') | Out-Null; Write-Host 'Safe stop requested.'; exit }
$pidf = Join-Path $ctl 'worker.pid'
if (Test-Path $pidf) {
  $wp = [int](Get-Content $pidf)
  $w = Get-CimInstance Win32_Process -Filter "ProcessId=$wp" -ErrorAction SilentlyContinue
  if ($w -and $w.CommandLine -like '*worker.py*') {
    Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $wp } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Stop-Process -Id $wp -Force -ErrorAction SilentlyContinue
    Write-Host "Emergency stop: worker $wp and its child processes killed. Interrupted tasks return to pending on next start."
  } else { Write-Host "PID $wp is not a workforce worker; nothing killed." }
  Remove-Item $pidf -ErrorAction SilentlyContinue
} else { Write-Host 'No worker.pid found.' }
