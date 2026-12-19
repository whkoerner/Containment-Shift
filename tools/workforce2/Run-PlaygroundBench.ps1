# Controlled performance benchmark of the playground player (creature counts x LOD/animation/shadow/collision/lighting/quality). Unattended; a window is visible while it runs.
param([switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
$ws = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Containment Shift'
$exe = "$ws\Playground\build\AssetPlayground.exe"
$stamp = (Get-Date).ToString('yyyyMMdd-HHmm'); $out = Join-Path $root "reports\unity\bench\$stamp"
$st = [ordered]@{ started = (Get-Date).ToString('s'); exe = $exe; out = $out; result = 'running' }
function Save { ($st | ConvertTo-Json) | Set-Content -Encoding UTF8 (Join-Path $root 'reports\unity\bench-status.json') }
if (-not (Test-Path $exe)) { $st.result = 'blocked: no playground build'; Save; exit 1 }
New-Item -ItemType Directory -Force $out | Out-Null; Save
$p = Start-Process $exe -ArgumentList @('-screen-width','1280','-screen-height','720','-screen-fullscreen','0','-logFile',"`"$out\player.log`"",'-cs-bench',"`"$out`"") -PassThru
if (-not $p.WaitForExit(1500000)) { Stop-Process -Id $p.Id -Force; $st.result = 'failed: timeout 25 min (player stopped)' } else { $st.exit_code = $p.ExitCode; $st.result = if (Test-Path "$out\bench.csv") { 'ok' } else { 'failed: no bench.csv (see player.log)' } }
$st.finished = (Get-Date).ToString('s'); Save
