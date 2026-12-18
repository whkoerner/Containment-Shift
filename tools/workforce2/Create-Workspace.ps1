# Creates/refreshes the "Containment Shift" desktop workspace. Shortcuts are created ONLY for targets that exist; each one is verified and listed in reports\workspace-verify.json.
param([switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$ws = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Containment Shift'
New-Item -ItemType Directory -Force $ws, "$ws\_tools", "$ws\Builds", "$ws\Reports", "$ws\Playground", "$ws\_unity" | Out-Null
$unity = 'C:\Program Files\Unity\Hub\Editor\6000.6.7f1\Editor\Unity.exe'
$proj = "$ws\_unity\projects\playground"
# --- helper launchers (plain text, readable)
@'
# Starts the newest Windows build under ..\Builds (prefers builds marked kind=stable). Never starts anything that is not an existing exe.
$ws = Split-Path -Parent $PSScriptRoot
$cands = Get-ChildItem "$ws\Builds" -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path "$($_.FullName)\ContainmentShift.exe" } | Sort-Object Name -Descending
$pick = $null
foreach ($d in $cands) { $m = Get-Content "$($d.FullName)\build.json" -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json; if ($m.kind -eq 'stable') { $pick = $d; break } }
if (-not $pick -and $cands) { $pick = $cands[0] }
if (-not $pick) { Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('No playable build exists yet. Run "35 - Build Containment Shift (Unity)" in the Asset Studio folder.','Containment Shift'); exit 1 }
$m = Get-Content "$($pick.FullName)\build.json" -Raw | ConvertFrom-Json
Add-Type -AssemblyName PresentationFramework
[void][System.Windows.MessageBox]::Show("Starting build $($pick.Name)`nkind: $($m.kind)`ncommit: $($m.commit)`nbranch: $($m.branch)`nSee build.json in that folder for features/limitations. This is a development build.",'Containment Shift - Play Latest Game')
Start-Process "$($pick.FullName)\ContainmentShift.exe" -WorkingDirectory $pick.FullName
'@ | Set-Content -Encoding UTF8 "$ws\_tools\Play-Latest.ps1"
"@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -File `"%~dp0Play-Latest.ps1`"`r`n" | Set-Content -Encoding ASCII "$ws\_tools\Play-Latest.cmd"
"@echo off`r`nstart `"`" `"$unity`" -projectPath `"$proj`"`r`n" | Set-Content -Encoding ASCII "$ws\_tools\Open-Unity-Project.cmd"
$wsh = New-Object -ComObject WScript.Shell
$items = @(
 @('01 - Open Game Creator Studio', (Join-Path $root 'Asset Studio.cmd'), ''),
 @('02 - Play Latest Game', "$ws\_tools\Play-Latest.cmd", ''),
 @('03 - Open Unity Project', "$ws\_tools\Open-Unity-Project.cmd", $proj),
 @('04 - Launch Asset Playground', "$ws\Playground\build\AssetPlayground.exe", '-screen-fullscreen 0 -screen-width 1280 -screen-height 720'),
 @('05 - Approved Assets', (Join-Path $root 'production\output'), ''),
 @('06 - Assets Awaiting Review', (Join-Path $root 'production\awaiting_review'), ''),
 @('07 - Latest Development Report', "$ws\Reports\LATEST-DEVELOPMENT-REPORT.md", ''),
 @('08 - Import Assets Here', (Join-Path $root 'production\Inbox'), ''),
 @('09 - Previous Game Builds', "$ws\Builds", ''))
$out = @()
foreach ($i in $items) {
  $name = $i[0]; $tgt = $i[1]; $need = if ($i[2]) { $i[2] } else { $tgt }; $lnk = "$ws\$name.lnk"
  if (Test-Path $need) { $s = $wsh.CreateShortcut($lnk); $s.TargetPath = $tgt; $s.WorkingDirectory = Split-Path $tgt; $s.Save(); $out += [ordered]@{ shortcut = $name; target = $tgt; exists = $true } }
  else { if (Test-Path $lnk) { Remove-Item $lnk -Force }; $out += [ordered]@{ shortcut = $name; target = $tgt; exists = $false; note = 'NOT created: target does not exist yet' } }
}
$ver = foreach ($o in $out) { if ($o.exists) { $l = "$ws\$($o.shortcut).lnk"; $o.verified = ((Test-Path $l) -and ($wsh.CreateShortcut($l).TargetPath -eq $o.target) -and (Test-Path $o.target)) }; $o }
New-Item -ItemType Directory -Force (Join-Path $root 'reports') | Out-Null
($ver | ConvertTo-Json -Depth 4) | Set-Content -Encoding UTF8 (Join-Path $root 'reports\workspace-verify.json')
