# P0 deployment validation on the laptop, in order, each step logged to reports\studio-restart-validation.txt:
#  1 restart ONLY the Studio web server (Restart-Studio.ps1)   2 prove the running server is the installed commit (startup stamp vs VERSION.json)
#  3 re-verify the vendored decimator (Install-Vendor.ps1; idempotent, no download if already verified)
#  4 approval-blocker diagnostic through the Studio API (tests\blocker_diagnostic_windows.py) on an EXISTING generated mesh (no regeneration)
param([string]$Source = "")
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $root 'reports\studio-restart-validation.txt'
function Log($m) { $l = "$(Get-Date -Format s) $m"; Write-Host $l; Add-Content $log $l }
Log "=== validation start"
$before = $null; try { $before = Get-Content (Join-Path $root 'reports\studio-startup.json') -Raw | ConvertFrom-Json } catch {}
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'Restart-Studio.ps1')
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
  Start-Sleep -Seconds 2
  try { $s = Get-Content (Join-Path $root 'reports\studio-startup.json') -Raw | ConvertFrom-Json; if (-not $before -or $s.pid -ne $before.pid) { $c = New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1', 8765); $c.Close(); $ok = $true; break } } catch {}
}
$v = Get-Content (Join-Path $root 'VERSION.json') -Raw | ConvertFrom-Json
if (-not $ok) { Log "FAIL Studio did not come back (new pid + port 8765) within 80 s"; exit 1 }
Log ("restarted: old pid {0} -> new pid {1}; running commit {2}; installed commit {3}" -f $before.pid, $s.pid, $s.version.commit, $v.commit)
if ($s.version.commit -ne $v.commit) { Log "FAIL running commit differs from installed"; exit 1 }
Log "PASS running server = installed commit $($v.commit)"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'Install-Vendor.ps1')
Log "vendor installer exit $LASTEXITCODE (0 = verified)"
if (-not $Source) { $Source = Join-Path $root 'production\output\CS-0010\rev-001\run-20261219-000329\attempt-01\comfy\CS-0010_r001_a01_00001_.glb' }
$py = (Get-Command python).Source
& $py (Join-Path $root 'tests\blocker_diagnostic_windows.py') $Source 2>&1 | ForEach-Object { Log $_ }
Log "blocker diagnostic exit $LASTEXITCODE (0 = all expectations hold); details reports\blocker-diagnostic.json"
Log "=== validation end"
