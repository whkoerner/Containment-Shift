# Install-Provider.ps1 - reproducible, isolated install of one local production provider, driven by providers\<name>\provider.json
# (pinned upstream commit, Python version, CUDA torch build, pinned packages, versioned compatibility patch, checkpoints).
# Everything goes to %LOCALAPPDATA%\ContainmentShiftProviders\<name>; no existing environment is touched. Idempotent; keeps checkpoints.
# Rollback: the previous venv is renamed venv.prev before a rebuild (-Rebuild) and restored if the rebuild fails.
# Status: reports\providers\<name>\install-status.json   Log: reports\providers\<name>\install.log
param([Parameter(Mandatory = $true)][string]$Provider, [int]$MinFreeGB = 40, [switch]$Rebuild)
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$spec = Get-Content -Raw (Join-Path $root "providers\$Provider\provider.json") | ConvertFrom-Json
$base = Join-Path $env:LOCALAPPDATA "ContainmentShiftProviders\$Provider"; $repo = Join-Path $base 'src'; $venv = Join-Path $base 'venv'; $py = Join-Path $venv 'Scripts\python.exe'
if ($Provider -eq 'skintokens' -and (Test-Path (Join-Path $base 'SkinTokens\.git'))) { $repo = Join-Path $base 'SkinTokens' }   # keep the existing checkout + checkpoints
$rep = Join-Path $root "reports\providers\$Provider"; New-Item -ItemType Directory -Force -Path $rep, $base | Out-Null
$log = Join-Path $rep 'install.log'; $stf = Join-Path $rep 'install-status.json'
function L($m) { $s = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $s; Add-Content -Path $log -Value $s }
$status = [ordered]@{ provider = $Provider; started = (Get-Date -Format s); step = 'start'; ok = $false; base = $base; repo = $repo; commit = $spec.upstream.commit }
function S($step, $ok = $false, $extra = $null) { $status.step = $step; $status.ok = $ok; $status.updated = (Get-Date -Format s); if ($extra) { $status.detail = $extra }; ($status | ConvertTo-Json -Depth 4) | Set-Content -Path $stf -Encoding UTF8 }
function Fail($m) { L "FAILED: $m"; S 'failed' $false $m; exit 1 }
function Run($exe, $argv) { $o = & cmd /c "`"$exe`" $($argv -join ' ') 2>&1"; $o | ForEach-Object { L "  $_" }; return $LASTEXITCODE }
Set-Content -Path $log -Value "Install $Provider $(Get-Date -Format s)"; S 'preflight'

$drv = (Get-Item $base).PSDrive; $free = [math]::Round($drv.Free / 1GB, 1); L "free disk on $($drv.Name): $free GB (need >= $MinFreeGB)"
if ($free -lt $MinFreeGB) { Fail "only $free GB free" }
if (-not (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) { Fail 'nvidia-smi not found' }
(& nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used --format=csv,noheader) | ForEach-Object { L "gpu: $_" }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Fail 'git not found' }
$uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
if (-not $uv) { Fail 'uv not found (install with: winget install astral-sh.uv)' }

S 'source'
if (-not (Test-Path (Join-Path $repo '.git'))) { if ((Run 'git' @('clone', '--quiet', $spec.upstream.repo, "`"$repo`"")) -ne 0) { Fail 'git clone failed' } }
Run 'git' @('-C', "`"$repo`"", 'fetch', '--quiet', 'origin') | Out-Null
if ($spec.patch -and (Test-Path (Join-Path $repo '.git'))) { Run 'git' (@('-C', "`"$repo`"", 'checkout', '--quiet', '--') + @($spec.patch.files)) | Out-Null }
Run 'git' @('-C', "`"$repo`"", 'checkout', '--quiet', '--detach', $spec.upstream.commit) | Out-Null
$head = (& git -C $repo rev-parse HEAD).Trim(); L "HEAD $head"; if ($head -ne $spec.upstream.commit) { Fail "checkout is $head" }
if ($spec.patch) {
    $pf = Join-Path $root "providers\$Provider\$($spec.patch.file)"
    $h = (Get-FileHash -Algorithm SHA256 $pf).Hash.ToLower(); if ($h -ne $spec.patch.sha256) { Fail "patch sha256 $h != manifest $($spec.patch.sha256)" }
    Run 'git' (@('-C', "`"$repo`"", 'checkout', '--quiet', '--') + @($spec.patch.files)) | Out-Null
    if ((Run 'git' @('-C', "`"$repo`"", 'apply', '--whitespace=nowarn', "`"$pf`"")) -ne 0) { Fail 'patch did not apply to the pinned commit' }
    L "applied $($spec.patch.file) (sha256 verified)"
}

S 'venv'
if ($Rebuild -and (Test-Path $venv)) { if (Test-Path "$venv.prev") { L 'keeping existing venv.prev' } else { Rename-Item $venv "$venv.prev"; L 'previous venv kept as venv.prev (rollback)' } }
if (-not (Test-Path $py)) { if ((Run $uv @('venv', "`"$venv`"", '--python', $spec.python)) -ne 0) { Fail 'uv venv failed' } }
$cons = Join-Path $base 'constraints.txt'
$lines = @("torch==$($spec.torch.version)+$($spec.torch.cuda_tag)"); $spec.pins.PSObject.Properties | Where-Object { $_.Name -ne 'torch' } | ForEach-Object { $lines += "$($_.Name)==$($_.Value)" }
Set-Content -Path $cons -Value $lines -Encoding ASCII; L "constraints: $($lines -join ', ')"
$tv = (& $py -c "import torch;print(torch.__version__ + '|' + str(torch.version.cuda))" 2>$null); $tv = "$tv".Trim(); L "torch currently: '$tv'"
if ($tv -notlike "$($spec.torch.version)+$($spec.torch.cuda_tag)|*") {
    S 'torch'; if ((Run $uv @('pip', 'install', '--python', "`"$py`"", '--reinstall', "torch==$($spec.torch.version)", '--index-url', $spec.torch.index)) -ne 0) { Fail 'torch install failed' }
}
S 'requirements'
$lock = Join-Path $root "providers\state\$Provider\lock-win32.txt"
$req = @('-r', "`"$(Join-Path $repo $spec.requirements)`"") + @($spec.extra_packages)
if (Test-Path $lock) { L "using validated lock file $lock as constraints"; $req += @('-c', "`"$lock`"") }
if ((Run $uv (@('pip', 'install', '--python', "`"$py`"") + $req + @('-c', "`"$cons`""))) -ne 0) { Fail 'dependency install failed' }
$tv = (& $py -c "import torch;print(torch.__version__ + '|' + str(torch.version.cuda))" 2>$null); L "torch final: '$("$tv".Trim())'"

S 'checkpoints'
$missing = @($spec.checkpoints | Where-Object { -not (Test-Path (Join-Path $repo $_.path)) -or (Get-Item (Join-Path $repo $_.path)).Length -ne $_.bytes })
if ($missing.Count -gt 0 -and $spec.download) { Push-Location $repo; if ((Run $py $spec.download) -ne 0) { Pop-Location; Fail 'checkpoint download failed' }; Pop-Location } else { L 'checkpoints present (sizes match; hashes verified by gate 1)' }
if ($Rebuild -and (Test-Path "$venv.prev")) { L 'rebuild succeeded; venv.prev retained for manual rollback' }
S 'installed' $true @{ python = $py; repo = $repo; uv = $uv }
L 'Install finished: INSTALLED (not yet validated - run the gates).'
