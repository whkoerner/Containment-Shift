# Unattended validation of the playground player: spawns each staged asset, plays clips, cycles LODs, saves screenshots + log. (Window appears briefly.)
param([switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
& (Join-Path $root 'Create-Workspace.ps1')
$ws = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Containment Shift'
$exe = "$ws\Playground\build\AssetPlayground.exe"; $out = Join-Path $root 'reports\unity\playground-shots'
$st = [ordered]@{ started = (Get-Date).ToString('s'); exe = $exe; result = 'running' }
function Save { ($st | ConvertTo-Json) | Set-Content -Encoding UTF8 (Join-Path $root 'reports\unity\playground-shots-status.json') }
if (-not (Test-Path $exe)) { $st.result = 'blocked: no playground build'; Save; exit 1 }
if (Test-Path $out) { Remove-Item $out -Recurse -Force }; New-Item -ItemType Directory -Force $out | Out-Null
$p = Start-Process $exe -ArgumentList @('-screen-width','1280','-screen-height','720','-screen-fullscreen','0','-logFile',"`"$out\player.log`"",'-cs-autoshot',"`"$out`"") -PassThru
if (-not $p.WaitForExit(240000)) { Stop-Process -Id $p.Id -Force; $st.result = 'failed: timeout (player stopped)' } else { $st.exit_code = $p.ExitCode; $st.result = if (Test-Path "$out\autoshot.log") { 'ok' } else { 'failed: no autoshot.log' } }
$st.files = @(Get-ChildItem $out -Filter *.png | ForEach-Object Name); $st.finished = (Get-Date).ToString('s'); Save
