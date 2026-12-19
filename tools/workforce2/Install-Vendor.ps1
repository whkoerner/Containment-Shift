# Reproducibly installs the third-party Python packages that run INSIDE Blender (see vendor.lock.json).
# - Detects the Python version of the Blender named in config.json (vendor dir = vendor\py<XY>).
# - Downloads each pinned wheel from PyPI (or reuses vendor\wheels\ if already present), verifies its SHA-256 against the lock, and extracts it.
# - Never deletes: an existing vendor\py<XY> is renamed to vendor\py<XY>.bak-<timestamp> before the new one is moved in (rollback = rename back).
# - Finishes by running blender\vendor_check.py headless and writing reports\vendor-check.json (actual import + real decimation, not a file-exists check).
# Idempotent: if the installed version already matches the lock and the check passes, it does nothing unless -Force.
param([switch]$Force)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $root 'reports\vendor-install.txt'; New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
function Log($m) { $l = "$(Get-Date -Format s) $m"; Write-Host $l; Add-Content $log $l }
$lock = Get-Content (Join-Path $root 'vendor.lock.json') -Raw | ConvertFrom-Json
$cfg = Get-Content (Join-Path $root 'config.json') -Raw | ConvertFrom-Json
$blender = $cfg.blender_exe
if (-not (Test-Path $blender)) { Log "FAIL Blender not found at $blender (config.json blender_exe)"; exit 2 }

function Invoke-Check {
  $out = Join-Path $root 'reports\vendor-check.json'
  & $blender --background --factory-startup --python (Join-Path $root 'blender\vendor_check.py') -- $out 2>&1 | Out-Null
  if (-not (Test-Path $out)) { return $null }
  return Get-Content $out -Raw | ConvertFrom-Json
}

$pv = (& $blender --background --factory-startup --python-expr "import sys;print('PYVER=%d%d' % sys.version_info[:2])" 2>&1) -join "`n"
$m = [regex]::Match($pv, 'PYVER=(\d+)'); if (-not $m.Success) { Log "FAIL could not read Blender's Python version"; exit 3 }
$xy = $m.Groups[1].Value; $tag = "cp$xy"; $pydir = Join-Path $root "vendor\py$xy"; $wheels = Join-Path $root 'vendor\wheels'
New-Item -ItemType Directory -Force $wheels | Out-Null
Log "Blender $blender uses Python $xy -> $pydir"

if (-not $Force -and (Test-Path $pydir)) {
  $present = $true
  foreach ($p in $lock.packages) { if (-not (Test-Path (Join-Path $pydir ("{0}-{1}.dist-info" -f $p.import, $p.version)))) { $present = $false } }
  if ($present) { $c = Invoke-Check; if ($c -and $c.ok) { Log "OK already installed and verified (decimator=$($c.decimator)); use -Force to reinstall"; exit 0 } }
}

$stage = Join-Path $root "vendor\.staging-py$xy-$(Get-Date -Format yyyyMMddHHmmss)"; New-Item -ItemType Directory -Force $stage | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
foreach ($p in $lock.packages) {
  $f = $p.files | Where-Object { $_.python_tag -eq $tag -and $_.platform -eq 'win_amd64' } | Select-Object -First 1
  if (-not $f) { Log "FAIL no pinned win_amd64 wheel for $($p.name) $($p.version) / $tag. Blender's Python changed: add the matching file to vendor.lock.json (PyPI JSON gives url+sha256). Until then refine.py uses its fallback: $($p.fallback)"; exit 4 }
  $whl = Join-Path $wheels $f.filename
  if (-not (Test-Path $whl)) { Log "download $($f.url)"; Invoke-WebRequest -Uri $f.url -OutFile $whl -UseBasicParsing }
  $h = (Get-FileHash $whl -Algorithm SHA256).Hash.ToLower()
  if ($h -ne $f.sha256) { $bad = "$whl.hash-mismatch-$(Get-Date -Format yyyyMMddHHmmss)"; Rename-Item $whl $bad; Log "FAIL sha256 mismatch for $($f.filename): got $h expected $($f.sha256) (kept as $bad)"; exit 5 }
  Log "verified $($f.filename) sha256=$h"
  [System.IO.Compression.ZipFile]::ExtractToDirectory($whl, $stage)
}
if (Test-Path $pydir) { $bak = "$pydir.bak-$(Get-Date -Format yyyyMMddHHmmss)"; Rename-Item $pydir $bak; Log "previous install kept at $bak" }
Rename-Item $stage $pydir
$c = Invoke-Check
if ($c -and $c.ok) { Log "OK installed and verified: decimator=$($c.decimator) sphere $($c.source_tris)->$($c.result_tris) tris (target $($c.target_tris))"; exit 0 }
Log "FAIL installed but the Blender check did not pass; see reports\vendor-check.json. refine.py will use its fallback."; exit 6
