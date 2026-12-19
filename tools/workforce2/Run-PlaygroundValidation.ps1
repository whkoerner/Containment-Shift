# Rebuilds the Unity Asset Playground THROUGH THE INSTALLED STUDIO API (app/studio_client.py) and waits for the unattended screenshot check.
# Optional request file reports\playground-stage-request.json: [{"path": "...", "id": "...", "kind": "candidate|job", "name": "..."}] is staged first
# via POST /api/unity/send_to_playground, then renamed to *.done-<timestamp> (kept). Log: reports\playground-validation.txt
$root = Split-Path -Parent $MyInvocation.MyCommand.Path; $log = Join-Path $root 'reports\playground-validation.txt'
function Log($m) { $l = "$(Get-Date -Format s) $m"; Write-Host $l; Add-Content $log $l }
$py = (Get-Command python).Source; $cl = Join-Path $root 'app\studio_client.py'
Log "=== playground validation start"
$req = Join-Path $root 'reports\playground-stage-request.json'
if (Test-Path $req) {
  foreach ($e in (Get-Content $req -Raw | ConvertFrom-Json)) {
    $args_ = @($cl, 'stage', '--path', $e.path, '--id', $e.id, '--kind', $(if ($e.kind) { $e.kind } else { 'candidate' }))
    if ($e.name) { $args_ += @('--name', $e.name) }
    & $py @args_ 2>&1 | ForEach-Object { Log "stage $($e.id): $_" }
  }
  Rename-Item $req "$req.done-$(Get-Date -Format yyyyMMddHHmmss)"
}
& $py $cl build-playground --wait 1200 2>&1 | ForEach-Object { Log $_ }
Log "build-playground exit $LASTEXITCODE"
Log "=== playground validation end"
