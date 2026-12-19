# Run-SkinTokensBench.ps1 - measured SkinTokens runs on the local GPU (peak VRAM, RAM, time, repeatability, GPU memory recovery).
# Reads meshes from benchmarks\meshes\*.glb in this folder; writes reports\skintokens-bench\<stamp>\results.json. Does not touch other environments.
param([int]$Runs = 2)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$base = Join-Path $env:LOCALAPPDATA 'ContainmentShiftProviders\skintokens'; $py = Join-Path $base 'venv\Scripts\python.exe'; $repo = Join-Path $base 'SkinTokens'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'; $out = Join-Path $root "reports\skintokens-bench\$stamp"; New-Item -ItemType Directory -Force -Path $out | Out-Null
$log = Join-Path $out 'bench.log'
if (-not (Test-Path $py)) { "venv missing - run Install-SkinTokens.ps1 first" | Tee-Object -FilePath $log; exit 1 }
# SkinTokens imports scipy/requests/tqdm but does not list them in requirements.txt (found by scanning its imports). Install into the isolated venv only; torch stays pinned.
$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) { "uv not found on PATH" | Tee-Object -FilePath $log -Append; exit 1 }
$cons = Join-Path $base 'constraints.txt'
& uv pip install --python $py scipy requests tqdm -c $cons 2>&1 | Tee-Object -FilePath $log -Append
$chk = & $py -c "import scipy, requests, tqdm, gradio, bottle, tornado, omegaconf, einops, lightning, transformers, diffusers, trimesh, open3d, bpy, addict, box, fast_simplification, huggingface_hub, torch; print('imports ok', torch.__version__)" 2>&1
"preflight: $chk" | Tee-Object -FilePath $log -Append
if ("$chk" -notmatch 'imports ok') { "PREFLIGHT FAILED - a dependency is missing; see line above. Benchmark not started." | Tee-Object -FilePath $log -Append; exit 1 }
$meshes = @(Get-ChildItem (Join-Path $root 'benchmarks\meshes') -Filter *.glb | Sort-Object Length | ForEach-Object { $_.FullName })
$meshes += (Join-Path $repo 'examples\giraffe.glb')
"meshes: $($meshes -join '; ')" | Tee-Object -FilePath $log
& $py (Join-Path $root 'providers\skintokens\run_bench.py') $repo $out $Runs @meshes 2>&1 | Tee-Object -FilePath $log -Append
"finished $(Get-Date -Format s)" | Tee-Object -FilePath $log -Append
