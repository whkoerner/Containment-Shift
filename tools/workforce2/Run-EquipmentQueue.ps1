# Unattended equipment + environment production (no model, no network). Blender 5.3 on this laptop. Resumable: approved items are skipped on rerun.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$py = if (Test-Path (Join-Path $root 'venv\Scripts\python.exe')) { Join-Path $root 'venv\Scripts\python.exe' } else { 'python' }
$out = Join-Path $root ('production\equipment\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force $out | Out-Null
$log = Join-Path $out 'run.log'
& $py (Join-Path $root 'equipment_queue.py') (Join-Path $root 'queues\equipment_baseline.json') (Join-Path $out 'equipment') --blender $blender *>&1 | Tee-Object $log
foreach ($seed in 1,2,3) {
  & $blender --background --factory-startup --python (Join-Path $root 'blender\station.py') -- $seed (Join-Path $out "environment\CS-R0002-seed$seed") *>&1 | Select-String 'LAYOUT_JSON|ENV_JSON|Error' | Tee-Object $log -Append
}
Write-Host "Done. Results: $out (queue_result.json + manifests). Assets are NOT imported into any Unity project."
