# Restarts ONLY the Asset Studio web server (studio\server.py) so the installed UI/server code is current. Never touches the production worker, Blender, ComfyUI or Ollama.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $root 'reports\studio-restart.log'; New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
$procs = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -like '*studio\server.py*' -and $_.Name -match 'python' }
foreach ($p in $procs) { Add-Content $log "$(Get-Date -Format s) stopping Studio server pid $($p.ProcessId)"; Stop-Process -Id $p.ProcessId -Force }
Start-Sleep -Seconds 2
Add-Content $log "$(Get-Date -Format s) starting Studio"
Start-Process (Join-Path $root 'Asset Studio.cmd')
