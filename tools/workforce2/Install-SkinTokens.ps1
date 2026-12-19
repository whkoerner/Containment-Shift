# Install-SkinTokens.ps1 - isolated install of VAST-AI SkinTokens (MIT) as a LOCAL rigging provider candidate.
# Everything heavy goes to %LOCALAPPDATA%\ContainmentShiftProviders\skintokens (own venv; no existing environment is touched,
# no system Python/CUDA/driver change). Idempotent: safe to re-run. Pinned upstream commit; Studio's SDPA patch is applied on top.
# Log: reports\skintokens-install.txt   Status: reports\skintokens-status.json
param([string]$Commit = '273b691d35989d71cd17ff2895fdc735097b92d1', [int]$MinFreeGB = 40)
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$base = Join-Path $env:LOCALAPPDATA 'ContainmentShiftProviders\skintokens'
$repo = Join-Path $base 'SkinTokens'; $venv = Join-Path $base 'venv'; $py = Join-Path $venv 'Scripts\python.exe'
$log = Join-Path $root 'reports\skintokens-install.txt'; $stf = Join-Path $root 'reports\skintokens-status.json'
New-Item -ItemType Directory -Force -Path (Split-Path $log), $base | Out-Null
function L($m) { $s = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $s; Add-Content -Path $log -Value $s }
$status = [ordered]@{ started = (Get-Date -Format s); step = 'start'; ok = $false; base = $base; commit = $Commit }
function S($step, $ok = $false, $extra = $null) { $status.step = $step; $status.ok = $ok; $status.updated = (Get-Date -Format s); if ($extra) { $status.detail = $extra }; ($status | ConvertTo-Json) | Set-Content -Path $stf -Encoding UTF8 }
function Fail($m) { L "FAILED: $m"; S 'failed' $false $m; exit 1 }
function Run($exe, $argv) { & $exe @argv 2>&1 | ForEach-Object { L "  $_" }; return $LASTEXITCODE }
Set-Content -Path $log -Value "SkinTokens install $(Get-Date -Format s)"
S 'preflight'

# ---- preflight (no changes)
$drv = (Get-Item $base).PSDrive; $free = [math]::Round($drv.Free / 1GB, 1); L "free disk on $($drv.Name): $free GB (need >= $MinFreeGB)"
if ($free -lt $MinFreeGB) { Fail "only $free GB free on $($drv.Name):, need $MinFreeGB" }
$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if (-not $smi) { Fail 'nvidia-smi not found (no NVIDIA driver on PATH)' }
(& nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used --format=csv,noheader) | ForEach-Object { L "gpu: $_" }
$git = Get-Command git -ErrorAction SilentlyContinue; if (-not $git) { Fail 'git not found' }
$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) {
    $wg = Get-Command winget -ErrorAction SilentlyContinue
    if ($wg) { L 'installing uv (MIT/Apache, user scope) via winget'; Run 'winget' @('install', '--id', 'astral-sh.uv', '-e', '--silent', '--accept-package-agreements', '--accept-source-agreements') | Out-Null
               $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + [Environment]::GetEnvironmentVariable('Path', 'Machine'); $uv = Get-Command uv -ErrorAction SilentlyContinue }
}
if (-not $uv) { Fail 'uv not available and winget could not install it' }
L "uv: $($uv.Source)"

# ---- source at the pinned commit (read-only clone; upstream is not modified)
S 'clone'
if (-not (Test-Path (Join-Path $repo '.git'))) { L 'cloning SkinTokens'; if ((Run 'git' @('clone', 'https://github.com/VAST-AI-Research/SkinTokens.git', $repo)) -ne 0) { Fail 'git clone failed' } }
Run 'git' @('-C', $repo, 'fetch', '--quiet', 'origin') | Out-Null
Run 'git' @('-C', $repo, 'checkout', '--quiet', '--detach', $Commit) | Out-Null
$head = (& git -C $repo rev-parse HEAD).Trim(); L "HEAD $head"; if ($head -ne $Commit) { Fail "checkout is $head, wanted $Commit" }
$patch = Join-Path $root 'providers\skintokens\sdpa-fallback.patch'
Run 'git' @('-C', $repo, 'checkout', '--quiet', '--', 'src/model/skin_vae_model.py', 'src/model/tokenrig.py', 'src/server/spec.py', 'src/server/bpy_server.py') | Out-Null
if ((Run 'git' @('-C', $repo, 'apply', '--whitespace=nowarn', $patch)) -ne 0) { Fail 'could not apply sdpa-fallback.patch' }
L 'applied sdpa-fallback.patch (no flash-attn wheel on Windows; PyTorch SDPA used instead)'

# ---- isolated environment: Python 3.11, torch 2.7.0 + cu128 (Blackwell sm_120 builds)
S 'venv'
if (-not (Test-Path $py)) { L 'creating venv (python 3.11)'; if ((Run 'uv' @('venv', $venv, '--python', '3.11')) -ne 0) { Fail 'uv venv failed' } }
S 'torch'
function TorchInfo { $o = & $py -c "import torch;print(torch.__version__ + '|' + str(torch.version.cuda))" 2>$null; return "$o".Trim() }
$have = TorchInfo; L "torch currently: '$have'"
if ($have -notlike '2.7.0*|12.8*') {
    L 'installing torch 2.7.0 cu128'
    if ((Run 'uv' @('pip', 'install', '--python', $py, '--reinstall', 'torch==2.7.0', 'torchvision==0.22.0', 'torchaudio==2.7.0', '--index-url', 'https://download.pytorch.org/whl/cu128')) -ne 0) { Fail 'torch install failed' }
    L "torch now: '$(TorchInfo)'"
}
S 'requirements'
L 'installing requirements.txt'
$cons = Join-Path $base 'constraints.txt'; Set-Content -Path $cons -Value @('torch==2.7.0+cu128', 'torchvision==0.22.0+cu128', 'torchaudio==2.7.0+cu128', 'diffusers==0.42.1') -Encoding ASCII
if ((Run 'uv' @('pip', 'install', '--python', $py, '-r', (Join-Path $repo 'requirements.txt'), '-c', $cons)) -ne 0) { L 'WARNING: requirements install reported errors (see above); continuing to the probe to see what is actually missing' }
L 'installing undeclared SkinTokens dependencies (scipy, requests, tqdm)'; Run 'uv' @('pip', 'install', '--python', $py, 'scipy', 'requests', 'tqdm', '-c', $cons) | Out-Null
$after = TorchInfo; L "torch after requirements: '$after'"
if ($after -notlike '2.7.0*|12.8*') {
    L 'requirements replaced torch; restoring cu128 build'
    if ((Run 'uv' @('pip', 'install', '--python', $py, '--reinstall', 'torch==2.7.0', 'torchvision==0.22.0', 'torchaudio==2.7.0', '--index-url', 'https://download.pytorch.org/whl/cu128')) -ne 0) { Fail 'torch restore failed' }
    L "torch final: '$(TorchInfo)'"
}
S 'models'
Push-Location $repo
if (-not (Test-Path (Join-Path $repo 'experiments\articulation_xl_quantization_256_token_4\grpo_1400.ckpt'))) { L 'downloading checkpoints (~GBs) and Qwen3-0.6B config'; if ((Run $py @('download.py', '--model')) -ne 0) { Pop-Location; Fail 'model download failed' } } else { L 'checkpoints already present' }
Pop-Location

# ---- stack probe (also records what is actually usable on this machine)
S 'probe'
$probe = @"
import sys,platform,json;r={'python':sys.version.split()[0],'os':platform.platform()}
import torch;r['torch']=torch.__version__;r['cuda']=torch.version.cuda;r['gpu_ok']=torch.cuda.is_available()
if r['gpu_ok']:
    p=torch.cuda.get_device_properties(0);r['device']=p.name;r['capability']=list(torch.cuda.get_device_capability(0));r['vram_mb']=int(p.total_memory/2**20);r['arch_list']=torch.cuda.get_arch_list()
    x=torch.randn(512,512,device='cuda',dtype=torch.bfloat16);r['bf16_matmul']=bool((x@x).float().abs().mean()>0)
    import torch.nn.functional as F;q=torch.randn(1,8,256,64,device='cuda',dtype=torch.bfloat16);r['sdpa_ok']=bool(F.scaled_dot_product_attention(q,q,q).isfinite().all())
for m in ('transformers','lightning','trimesh','open3d','bpy','fast_simplification','gradio'):
    try:
        __import__(m);r[m]='ok'
    except Exception as e: r[m]='ERR '+str(e)[:80]
print(json.dumps(r))
"@
$out = & $py -c $probe 2>&1; $out | ForEach-Object { L "probe: $_" }
$ok = ($LASTEXITCODE -eq 0) -and ("$out" -match '"gpu_ok": true') -and ("$out" -notmatch 'ERR ')
S 'done' $ok ("$out")
L ("Install step finished. ok={0}. Weights/venv: {1}" -f $ok, $base)
