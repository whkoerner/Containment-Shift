# Install-ComfyUI.ps1 - extract the downloaded ComfyUI portable build, place the model files,
# and verify the Blackwell GPU / CUDA / PyTorch stack. Isolated: touches only comfyui\ in this folder.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$c = Join-Path $root 'comfyui'
$dl = Join-Path $c '_dl'
$dest = Join-Path $c 'portable'
$log = Join-Path $root 'reports\comfyui-install.txt'
New-Item -ItemType Directory -Force -Path (Split-Path $log) | Out-Null
function L($m) { $s = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $s; Add-Content -Path $log -Value $s }
Set-Content -Path $log -Value "ComfyUI install $(Get-Date -Format s)"

$arc = Join-Path $dl 'ComfyUI_windows_portable_nvidia.7z'
if (-not (Test-Path $arc)) { L "MISSING archive $arc"; Read-Host 'Press Enter'; exit 1 }
L ("archive bytes: " + (Get-Item $arc).Length)

$py = Join-Path $dest 'ComfyUI_windows_portable\python_embeded\python.exe'
if (-not (Test-Path $py)) {
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    $z = @('C:\Program Files\7-Zip\7z.exe', 'C:\Program Files (x86)\7-Zip\7z.exe') | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($z) { L "extracting with $z"; & $z x $arc "-o$dest" -y | Out-Null }
    else { L 'extracting with Windows tar (libarchive)'; & tar.exe -xf $arc -C $dest 2>&1 | ForEach-Object { L "tar: $_" } }
}
if (-not (Test-Path $py)) {
    $found = Get-ChildItem $dest -Recurse -Filter python.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { L "python found at $($found.FullName)" } else { L 'EXTRACTION FAILED: no python.exe'; Read-Host 'Press Enter'; exit 1 }
}
$pr = Join-Path $dest 'ComfyUI_windows_portable'
L "portable root: $pr"

# model placement (move from _dl\models)
$map = @{
  'trellis_2_int8_convrot.safetensors'  = 'diffusion_models'
  'trellis_2_shape_vae_bf16.safetensors' = 'vae'
  'trellis_2_texture_vae_bf16.safetensors' = 'vae'
  'dino_v3_L_naf_fp32.safetensors'      = 'clip_vision'
  'moge_2_vitl_normal_fp16.safetensors' = 'geometry_estimation'
  'birefnet.safetensors'                = 'background_removal'
  'pixal3d_int8_convrot.safetensors'    = 'diffusion_models'
  'pixal3d_multiview_int8_convrot.safetensors' = 'diffusion_models'
}
foreach ($k in $map.Keys) {
    $src = Join-Path $dl "models\$k"
    if (Test-Path $src) {
        $d = Join-Path $pr "ComfyUI\models\$($map[$k])"
        New-Item -ItemType Directory -Force -Path $d | Out-Null
        Move-Item -Force $src (Join-Path $d $k)
        L "placed $k -> models\$($map[$k])"
    }
}

# stack verification
L '--- python / torch / CUDA ---'
$probe = "import sys,platform;print('python',sys.version.split()[0]);import torch;print('torch',torch.__version__,'cuda',torch.version.cuda);print('available',torch.cuda.is_available());" +
         "print('device',torch.cuda.get_device_name(0) if torch.cuda.is_available() else None);print('capability',torch.cuda.get_device_capability(0) if torch.cuda.is_available() else None);" +
         "print('arch_list',torch.cuda.get_arch_list());print('vram_total_mb',int(torch.cuda.get_device_properties(0).total_memory/2**20) if torch.cuda.is_available() else 0);" +
         "x=torch.randn(1024,1024,device='cuda',dtype=torch.float16);print('matmul_ok',float((x@x).float().abs().mean())>0)"
& $py -I -c $probe 2>&1 | ForEach-Object { L $_ }
L '--- comfyui version ---'
& $py -I -c "import sys;sys.path.insert(0,r'$pr\ComfyUI');import comfyui_version;print(comfyui_version.__version__)" 2>&1 | ForEach-Object { L $_ }
L 'Install step finished. See this log. This window closes in 15 s.'
Start-Sleep -Seconds 15
