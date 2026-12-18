# Builds a Windows development player of Containment Shift from an ISOLATED clone (never touches the owner's or other agents' checkouts).
# Output: Desktop\Containment Shift\Builds\<stamp>-<sha>-<name>\ (exe + build.json) and reports\unity\<name>-status.json
param([string]$Name = 'baseline', [string]$Branch = 'fix/annex-session-controls', [string]$Method = 'ContainmentShiftBuildAutomation.VerifyAndBuild',
      [string]$Kind = 'experimental', [switch]$Playground, [switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$rep = Join-Path $root 'reports\unity'; New-Item -ItemType Directory -Force $rep | Out-Null
if (-not $Inner) { Start-Process powershell -ArgumentList (@('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Name',$Name,'-Branch',$Branch,'-Method',$Method,'-Kind',$Kind,'-Inner') + $(if ($Playground) { @('-Playground') } else { @() })) -WindowStyle Hidden; exit }
$ErrorActionPreference = 'Continue'
$status = [ordered]@{ name = $Name; branch = $Branch; started = (Get-Date).ToString('s'); steps = @(); result = 'running' }
function Save { ($status | ConvertTo-Json -Depth 6) | Set-Content -Encoding UTF8 (Join-Path $rep "$Name-status.json") }
function Step($m) { $status.steps += ("{0} {1}" -f (Get-Date).ToString('HH:mm:ss'), $m); Save }
$ws = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Containment Shift'
$proj = Join-Path $ws "_unity\projects\$Name"; $logs = Join-Path $ws '_unity\logs'; New-Item -ItemType Directory -Force $logs, (Join-Path $ws 'Builds') | Out-Null
# 1. editor
$ver = '6000.6.7f1'; $unity = "C:\Program Files\Unity\Hub\Editor\$ver\Editor\Unity.exe"
if (-not (Test-Path $unity)) { $status.result = 'blocked: Unity editor not found'; Save; exit 1 }
$status.unity_exe = $unity; $lic = 'C:\ProgramData\Unity\Unity_lic.ulf'
$status.license_file_present = (Test-Path $lic); if ($status.license_file_present) { $status.license_file_modified = (Get-Item $lic).LastWriteTime.ToString('s') }
Step "Unity $ver found; license file present: $($status.license_file_present)"
# 2. isolated clone (local, from the existing validation clone, then refresh from GitHub when reachable)
$seed = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'ContainmentShift-Unity\_cs-validation\baseline-pr6'
if (-not (Test-Path (Join-Path $proj '.git'))) {
  New-Item -ItemType Directory -Force (Split-Path $proj) | Out-Null
  git clone --quiet $seed $proj 2>&1 | Out-Null; Step "cloned seed checkout -> $proj (exit $LASTEXITCODE)"
}
Push-Location $proj
$url = 'https://github.com/whkoerner/Containment-Shift.git'
git remote set-url origin $url 2>&1 | Out-Null
$f = git fetch --quiet origin $Branch 2>&1; Step "fetch origin $Branch exit $LASTEXITCODE $f"
$ref = if ($LASTEXITCODE -eq 0) { "origin/$Branch" } else { 'HEAD' }
git checkout --quiet --force -B "cs-build-$Name" $ref 2>&1 | Out-Null
$sha = (git rev-parse --short HEAD).Trim(); $full = (git rev-parse HEAD).Trim(); $status.commit = $full
Pop-Location
$exeRel = 'Builds\Windows\ContainmentShift.exe'; $exeName = 'ContainmentShift.exe'
if ($Playground) {
  # overlay the Studio-owned playground sources + staged assets into THIS isolated clone only
  Copy-Item (Join-Path $root 'unity_playground\Assets\*') (Join-Path $proj 'Assets') -Recurse -Force
  $py = (Get-Command python).Source; $o = & $py (Join-Path $root 'app\unity_bridge.py') stage-all --project $proj 2>&1; $status.staged = ($o -join ' '); Step "staged assets into playground project (exit $LASTEXITCODE)"
  $Method = 'ContainmentShift.PlaygroundEditor.PlaygroundBuilder.BuildPlayer'; $exeRel = 'Builds\Playground\AssetPlayground.exe'; $exeName = 'AssetPlayground.exe'
}
Step "building commit $sha ($ref)"
# 3. unity batch build
$log = Join-Path $logs "$Name-$sha.log"
$a = @('-batchmode','-nographics','-quit','-projectPath',"`"$proj`"",'-executeMethod',$Method,'-logFile',"`"$log`"") + $(if ($Playground) { @('-csOut',"`"$(Join-Path $proj $exeRel)`"") } else { @() })
$p = Start-Process -FilePath $unity -ArgumentList $a -PassThru -WindowStyle Hidden
Step "Unity started pid $($p.Id)"
$p.WaitForExit(3300000) | Out-Null
if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force; $status.result = 'failed: timeout'; Save; exit 2 }
$status.exit_code = $p.ExitCode; Step "Unity exited $($p.ExitCode)"
$txt = if (Test-Path $log) { Get-Content $log -Tail 400 -ErrorAction SilentlyContinue } else { @() }
$status.log = $log; $status.log_tail = ($txt | Select-Object -Last 25) -join "`n"
$lic_bad = ($txt -join "`n") -match 'No valid Unity Editor license|license.*(not|invalid)|Licensing::|Unity has not been activated'
# 4. collect build
$exeDir = Split-Path (Join-Path $proj $exeRel)
if ($p.ExitCode -eq 0 -and (Test-Path (Join-Path $exeDir $exeName)) -and $Playground) {
  $dest = Join-Path $ws 'Playground\build'; if (Test-Path $dest) { $prev = Join-Path $ws 'Playground\build-previous'; if (Test-Path $prev) { Remove-Item $prev -Recurse -Force }; Move-Item $dest $prev }
  New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null; Copy-Item $exeDir $dest -Recurse
  $meta = [ordered]@{ kind = 'asset-playground (experimental)'; commit_base = $full; built = (Get-Date).ToString('s'); unity = $ver; assets = (Get-Content (Join-Path $exeDir 'playground_report.json') -Raw | ConvertFrom-Json).assets }
  ($meta | ConvertTo-Json) | Set-Content -Encoding UTF8 (Join-Path $dest 'build.json'); $status.build = $dest; $status.result = 'built'
} elseif ($p.ExitCode -eq 0 -and (Test-Path (Join-Path $exeDir $exeName))) {
  $dest = Join-Path $ws ("Builds\{0}-{1}-{2}-{3}" -f (Get-Date).ToString('yyyyMMdd-HHmm'), $sha, $Name, $Kind)
  Copy-Item $exeDir $dest -Recurse
  $meta = [ordered]@{ repo = 'whkoerner/Containment-Shift'; branch = $Branch; commit = $full; built = (Get-Date).ToString('s'); unity = $ver; kind = $Kind; development_build = $true
    features_claimed = 'NONE verified here - see validation'; validation = 'Unity build succeeded (this run). Not play-tested by Claude; unity log: ' + $log }
  ($meta | ConvertTo-Json) | Set-Content -Encoding UTF8 (Join-Path $dest 'build.json')
  $status.build = $dest; $status.result = 'built'
} else { $status.result = if ($lic_bad) { 'blocked: Unity license/activation' } else { 'failed: see log_tail' } }
$status.finished = (Get-Date).ToString('s'); Save
