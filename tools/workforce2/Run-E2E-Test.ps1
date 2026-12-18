# Acceptance test launcher: submits a brief through the installed Studio HTTP API and waits (detached). Evidence: reports\e2e\<job>\evidence.json, reports\e2e.log
param([string]$Brief = 'briefs\marionette_fresh.txt', [string]$AssetId = 'CS-0003', [switch]$Inner)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Brief',$Brief,'-AssetId',$AssetId,'-Inner') -WindowStyle Hidden; exit }
$py = (Get-Command python).Source
& $py (Join-Path $root 'app\studio_client.py') submit --brief (Join-Path $root $Brief) --asset-id $AssetId --wait 7200 *> (Join-Path $root 'reports\e2e.log')
