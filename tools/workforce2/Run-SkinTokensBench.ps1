# Run-SkinTokensBench.ps1 - measured SkinTokens runs on the local GPU (peak VRAM, RAM, time, repeatability, GPU memory recovery).
# Reads meshes from benchmarks\meshes\*.glb in this folder; writes reports\skintokens-bench\<stamp>\results.json. Does not touch other environments.
param([int]$Runs = 2)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$base = Join-Path $env:LOCALAPPDATA 'ContainmentShiftProviders\skintokens'; $py = Join-Path $base 'venv\Scripts\python.exe'; $repo = Join-Path $base 'SkinTokens'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'; $out = Join-Path $root "reports\skintokens-bench\$stamp"; New-Item -ItemType Directory -Force -Path $out | Out-Null
$log = Join-Path $out 'bench.log'
if (-not (Test-Path $py)) { "venv missing - run Install-SkinTokens.ps1 first" | Tee-Object -FilePath $log; exit 1 }
# SkinTokens imports scipy/requests/tqdm but does not list them in requirements.txt (found by scanning its imports). Install into the isolated venv only; torch stays pinned.
# re-apply Studio's patch from a clean upstream copy of the patched files every run (idempotent; picks up patch updates)
& git -C $repo checkout --quiet -- src/model/skin_vae_model.py src/model/tokenrig.py src/server/spec.py src/server/bpy_server.py 2>&1 | Tee-Object -FilePath $log -Append
& git -C $repo apply --whitespace=nowarn (Join-Path $root 'providers\skintokens\sdpa-fallback.patch') 2>&1 | Tee-Object -FilePath $log -Append
if ($LASTEXITCODE -ne 0) { "PATCH FAILED - benchmark not started." | Tee-Object -FilePath $log -Append; exit 1 }
"patch applied (flash-attn -> PyTorch SDPA fallbacks incl. transformers attn_implementation)" | Tee-Object -FilePath $log -Append
$env:NO_PROXY = '127.0.0.1,localhost'; $env:no_proxy = '127.0.0.1,localhost'  # SkinTokens talks to its own local bpy server
$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) { "uv not found on PATH" | Tee-Object -FilePath $log -Append; exit 1 }
$cons = Join-Path $base 'constraints.txt'
# torch pinned to the Blackwell cu128 build; diffusers 0.43 removed diffusers.models.normalization.LayerNorm, which SkinTokens imports.
Set-Content -Path $cons -Value @('torch==2.7.0+cu128', 'torchvision==0.22.0+cu128', 'torchaudio==2.7.0+cu128', 'diffusers==0.42.1') -Encoding ASCII
cmd /c "uv pip install --python `"$py`" scipy requests tqdm diffusers==0.42.1 -c `"$cons`" 2>&1" | Tee-Object -FilePath $log -Append
# preflight: run demo.py's own import block (same modules the real run loads) plus the model modules, on the real GPU
$pre = "import sys,os;os.chdir(r'$repo');sys.path.insert(0,r'$repo');src=open('demo.py',encoding='utf-8').read();exec(compile(src.split('\nMODEL_CKPTS')[0],'demo_head','exec'),{'__name__':'demo_head'});import importlib;[importlib.import_module(m) for m in ('src.model.tokenrig','src.model.skin_vae_model','src.model.skin_vae.autoencoders')];import torch,diffusers;print('imports ok',torch.__version__,'diffusers',diffusers.__version__,'cuda',torch.cuda.is_available())"
$chk = & $py -W ignore -c $pre 2>&1 | Select-Object -Last 3
"preflight: $chk" | Tee-Object -FilePath $log -Append
if ("$chk" -notmatch 'imports ok') { "PREFLIGHT FAILED - a dependency is missing; see line above. Benchmark not started." | Tee-Object -FilePath $log -Append; exit 1 }
$meshes = @(Get-ChildItem (Join-Path $root 'benchmarks\meshes') -Filter *.glb | Sort-Object Length | ForEach-Object { $_.FullName })
$meshes += (Join-Path $repo 'examples\giraffe.glb')
"meshes: $($meshes -join '; ')" | Tee-Object -FilePath $log
& $py (Join-Path $root 'providers\skintokens\run_bench.py') $repo $out $Runs @meshes 2>&1 | Tee-Object -FilePath $log -Append
"finished $(Get-Date -Format s)" | Tee-Object -FilePath $log -Append
