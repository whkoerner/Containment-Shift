# Rebuilds the Unity Asset Playground THROUGH THE INSTALLED STUDIO API (app/studio_client.py) and waits for the unattended screenshot check.
# Optional request file reports\playground-stage-request.json: [{"path": "...", "id": "...", "kind": "candidate|job", "name": "..."}] is staged first
# via POST /api/unity/send_to_playground, then renamed to *.done-<timestamp> (kept). Log: reports\playground-validation.txt
$root = Split-Path -Parent $MyInvocation.MyCommand.Path; $log = Join-Path $root 'reports\playground-validation.txt'
function Log($m) { $l = "$(Get-Date -Format s) $m"; Write-Host $l; Add-Content $log $l }
$py = (Get-Command python).Source; $cl = Join-Path $root 'app\studio_client.py'
Log "=== playground validation start"
$v = Get-Content (Join-Path $root 'VERSION.json') -Raw | ConvertFrom-Json; $s = Get-Content (Join-Path $root 'reports\studio-startup.json') -Raw | ConvertFrom-Json
if ($s.version.commit -ne $v.commit) {
  Log "running Studio $($s.version.commit) != installed $($v.commit): restarting Studio first"; & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'Restart-Studio.ps1')
  for ($i = 0; $i -lt 40; $i++) { Start-Sleep 2; try { $n = Get-Content (Join-Path $root 'reports\studio-startup.json') -Raw | ConvertFrom-Json; if ($n.pid -ne $s.pid) { $c = New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1', 8765); $c.Close(); break } } catch {} }
  Log "Studio now pid $($n.pid) running $($n.version.commit)"
}
$req = Join-Path $root 'reports\playground-stage-request.json'
if (Test-Path $req) {
  foreach ($e in (Get-Content $req -Raw | ConvertFrom-Json)) {
    $path_ = $e.path
    if ($e.reprocess_source) {   # reprocess an existing generated mesh through the Studio first, then stage its refine output
      $o = & $py $cl reprocess --source $e.reprocess_source --asset-id $e.id --category $(if ($e.category) { $e.category } else { 'medium_prop' }) 2>&1 | Select-Object -Last 1
      Log "reprocess $($e.id): $o"; $path_ = Join-Path (($o | ConvertFrom-Json).dir) 'refine\r'
    }
    $args_ = @($cl, 'stage', '--path', $path_, '--id', $e.id, '--kind', $(if ($e.kind) { $e.kind } else { 'candidate' }))
    if ($e.name) { $args_ += @('--name', $e.name) }
    & $py @args_ 2>&1 | ForEach-Object { Log "stage $($e.id): $_" }
  }
  Rename-Item $req "$req.done-$(Get-Date -Format yyyyMMddHHmmss)"
}
& $py $cl build-playground --wait 1200 2>&1 | ForEach-Object { Log $_ }
Log "build-playground exit $LASTEXITCODE"
Log "=== playground validation end"
