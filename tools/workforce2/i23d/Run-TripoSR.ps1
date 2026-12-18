# Runs TripoSR on the Bellows crops (disposable test). Outputs to i23d\out. Logs: reports\i23d-run.txt
param([switch]$Inner)
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$log = Join-Path $root 'reports\i23d-run.txt'
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
$d = Join-Path $root 'i23d'; $py = Join-Path $d '.venv\Scripts\python.exe'
Set-Content $log "TripoSR run $(Get-Date)"
Push-Location (Join-Path $d 'TripoSR')
foreach ($n in 'hero_2x','threequarter_2x','side_2x') {
  $t = Get-Date
  $o = & $py run.py (Join-Path $d "input\$n.png") --device cuda:0 --mc-resolution 192 --output-dir (Join-Path $d "out\$n") --model-save-format obj 2>&1 | Out-String
  Add-Content $log ("== $n seconds=" + [math]::Round(((Get-Date)-$t).TotalSeconds,1)); Add-Content $log $o.Substring([Math]::Max(0,$o.Length-1200))
  Add-Content $log ((& nvidia-smi --query-gpu=memory.used,temperature.gpu --format=csv,noheader) -join ' ')
}
Pop-Location
Add-Content $log 'RUN DONE'
