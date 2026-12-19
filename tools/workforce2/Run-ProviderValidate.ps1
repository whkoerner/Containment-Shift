# Run-ProviderValidate.ps1 - "Install and Validate Provider": install if needed, then progressive gates (1 env, 2 model/checkpoint/helper,
# 3 GPU, 4 example inference, 6a validate, 5 Marionette inference, 6b validate). Stops at the first real failure with a classified blocker;
# bounded automatic recovery at most once per failure signature (ledger: providers\state\<name>\recovery.json).
# Report: reports\providers\<name>\<stamp>\validation.json   Latest state: providers\state\<name>\state.json
param([string]$Provider = 'skintokens', [string]$UpTo = '8', [switch]$Inner)
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$spec = Get-Content -Raw (Join-Path $root "providers\$Provider\provider.json") | ConvertFrom-Json
$base = Join-Path $env:LOCALAPPDATA "ContainmentShiftProviders\$Provider"; $py = Join-Path $base 'venv\Scripts\python.exe'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'; $out = Join-Path $root "reports\providers\$Provider\$stamp"; New-Item -ItemType Directory -Force -Path $out | Out-Null
$log = Join-Path $out 'run.log'
function L($m) { $s = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $s; Add-Content -Path $log -Value $s }
L "Install and Validate: $Provider (gates up to $UpTo)"
$ist = Join-Path $root "reports\providers\$Provider\install-status.json"
$installed = $false; try { $installed = ((Get-Content -Raw $ist | ConvertFrom-Json).ok -eq $true) -and (Test-Path $py) } catch { }
if (-not $installed) { L 'not installed (or last install incomplete): installing'; & (Join-Path $root 'Install-Provider.ps1') -Provider $Provider; if ($LASTEXITCODE -ne 0) { L 'INSTALL FAILED - see reports\providers\<name>\install.log'; exit 1 } }
$st = Get-Content -Raw $ist | ConvertFrom-Json; $repo = $st.detail.repo; $uv = $st.detail.uv
if (-not $repo) { $repo = Join-Path $base 'SkinTokens' }; if (-not $uv) { $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source }
# stale helper left by an earlier closed window: stop it only if it is this provider's own venv python running its helper script
if ($spec.helper) {
    $conn = Get-NetTCPConnection -LocalPort $spec.helper.port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($conn) {
        $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)" -ErrorAction SilentlyContinue
        if ($p -and $p.CommandLine -like "*ContainmentShiftProviders\$Provider\venv*" -and $p.CommandLine -like "*$($spec.helper.cmd[0])*") { L "stopping stale $Provider helper pid $($p.ProcessId) (started by an earlier provider run)"; Stop-Process -Id $p.ProcessId -Force; Start-Sleep 2 }
        elseif ($p) { L "port $($spec.helper.port) is used by another program (pid $($p.ProcessId)); not touching it" }
    }
}
$env:NO_PROXY = '127.0.0.1,localhost'; $env:no_proxy = '127.0.0.1,localhost'; $env:PYTHONWARNINGS = 'ignore'
$mar = Join-Path $root 'benchmarks\meshes\marionette_A_optimized.glb'
$args_ = @((Join-Path $root 'providers\validate.py'), '--provider', $Provider, '--repo', $repo, '--uv', $uv, '--out', $out, '--upto', $UpTo)
if (Test-Path $mar) { $args_ += @('--marionette', $mar) }
$base = Join-Path $root 'providers\baselines\marionette_A_studio_deform.json'
if (Test-Path $base) { $args_ += @('--baseline', $base) }
& $py @args_ 2>&1 | ForEach-Object { L "$_" }
L "finished. Report: $out\validation.json"
if (-not $Inner) { Read-Host 'Press Enter to close' }
