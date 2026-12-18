# Stop-ComfyUI.ps1 - stops only the ComfyUI process this workforce started (pid file + exact exe path).
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$c = Join-Path $root 'comfyui'
$py = Join-Path $c 'portable\ComfyUI_windows_portable\python_embeded\python.exe'
$pidf = Join-Path $c 'comfyui.pid'
if (-not (Test-Path $pidf)) { Write-Host 'no pid file; nothing to stop'; exit 0 }
$id = [int](Get-Content $pidf | Select-Object -First 1)
$p = Get-Process -Id $id -ErrorAction SilentlyContinue
if ($p -and $p.Path -eq $py) { Stop-Process -Id $id -Force; Write-Host "stopped ComfyUI pid $id" } else { Write-Host 'recorded pid is not our ComfyUI; nothing stopped' }
Remove-Item $pidf -ErrorAction SilentlyContinue
