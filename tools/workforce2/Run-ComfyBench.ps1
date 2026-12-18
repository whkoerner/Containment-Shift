# Real ComfyUI TRELLIS.2 benchmark on the Bellows practice reference (disposable, not a game asset). Detached; progress: reports\comfy-bench\progress.log
param([switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $root 'reports\comfy-bench'; New-Item -ItemType Directory -Force $out | Out-Null
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
$py = (Get-Command python).Source
$log = Join-Path $out 'progress.log'; Set-Content $log "bench start $(Get-Date -Format s)"
$img = Join-Path $root 'i23d\input\threequarter_2x.png'
& $py (Join-Path $root 'app\comfy_bench.py') --config (Join-Path $root 'config.json') --image $img --out (Join-Path $out 'bellows_tq_v2') --label bellows_tq_v2 --seed 56 --target-res 1024 *>> $log
Add-Content $log "bench end $(Get-Date -Format s)"
