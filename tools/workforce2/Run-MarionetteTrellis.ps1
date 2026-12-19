# CS-0003 Marionette: TRELLIS.2 image-to-3D from the owner-chosen concept images (A seed 1, C seed 1). Detached; progress: reports\marionette-trellis\progress.log
# Outputs stay under reports\ (outside the Unity project). Raw generator output only; refinement/rigging run afterwards.
param([switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $root 'reports\marionette-trellis'; New-Item -ItemType Directory -Force $out | Out-Null
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
$py = (Get-Command python).Source
$log = Join-Path $out 'progress.log'; Set-Content $log "marionette trellis start $(Get-Date -Format s)"
$src = Join-Path $root 'reports\concept-gen\CS-0003'
$jobs = @(@('A_s0','CS-0003_A_s0_00001_.png',56), @('C_s0','CS-0003_C_s0_00001_.png',57))
foreach ($j in $jobs) {
  Add-Content $log "== $($j[0]) $(Get-Date -Format s)"
  & $py (Join-Path $root 'app\comfy_bench.py') --config (Join-Path $root 'config.json') --image (Join-Path $src $j[1]) --out (Join-Path $out ("cand_" + $j[0])) --label ("marionette_" + $j[0]) --seed $j[2] --target-res 1024 *>> $log
}
Add-Content $log "marionette trellis end $(Get-Date -Format s)"
