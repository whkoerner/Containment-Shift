# Probe-ComfyUI.ps1 - start the workforce ComfyUI (localhost only), capture system_stats + object_info, stop it.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $root 'reports\comfyui-probe'; New-Item -ItemType Directory -Force -Path $out | Out-Null
$log = Join-Path $out 'probe.txt'; Set-Content $log "probe $(Get-Date -Format s)"
function L($m) { $s = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $s; Add-Content $log $s }
& (Join-Path $root 'Start-ComfyUI.ps1') | ForEach-Object { L $_ }
$ok = $false
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Seconds 2
    try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8188/system_stats' -TimeoutSec 3; if ($r.StatusCode -eq 200) { $ok = $true; break } } catch {}
}
if ($ok) {
    L 'server up'
    Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8188/system_stats' -OutFile (Join-Path $out 'system_stats.json')
    Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8188/object_info' -OutFile (Join-Path $out 'object_info.json') -TimeoutSec 120
    L ('listening: ' + ((Get-NetTCPConnection -LocalPort 8188 -State Listen | ForEach-Object { $_.LocalAddress }) -join ','))
} else { L 'server did not come up in 180 s' }
Copy-Item (Join-Path $root 'comfyui\logs\comfyui.out.log') (Join-Path $out 'comfyui.out.log') -ErrorAction SilentlyContinue
Copy-Item (Join-Path $root 'comfyui\logs\comfyui.err.log') (Join-Path $out 'comfyui.err.log') -ErrorAction SilentlyContinue
& (Join-Path $root 'Stop-ComfyUI.ps1') | ForEach-Object { L $_ }
L 'done; closing in 10 s'; Start-Sleep -Seconds 10
