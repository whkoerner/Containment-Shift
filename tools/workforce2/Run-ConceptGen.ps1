# Generate CS-0003 Marionette concept candidates with local SDXL (disposable references for owner approval). Detached; progress: reports\concept-gen\progress.log
param([switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $root 'reports\concept-gen'; New-Item -ItemType Directory -Force $out | Out-Null
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
$py = (Get-Command python).Source; $log = Join-Path $out 'progress.log'; Set-Content $log "concept gen start $(Get-Date -Format s)"
& $py (Join-Path $root 'app\concept_gen.py') --config (Join-Path $root 'config.json') --prompts (Join-Path $root 'concepts_prompts\CS-0003_marionette.json') --out (Join-Path $out 'CS-0003') --seeds 2 *>> $log
Add-Content $log "concept gen end $(Get-Date -Format s)"
