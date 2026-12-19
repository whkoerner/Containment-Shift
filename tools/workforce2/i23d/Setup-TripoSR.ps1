# Evaluates local image-to-3D (TripoSR, MIT license) in an ISOLATED uv venv. Nothing system-wide is changed. Logs: reports\i23d-setup.txt
# Detached: this script starts a hidden worker process and exits, so long downloads never block.
param([switch]$Inner)
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$log = Join-Path $root 'reports\i23d-setup.txt'
if (-not $Inner) { Start-Process powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$MyInvocation.MyCommand.Path,'-Inner') -WindowStyle Hidden; exit }
function L($m){ Add-Content $log ("$(Get-Date -Format HH:mm:ss) $m") }
function Run($label, $exe, $argv){ L "== $label"; $o = & $exe @argv 2>&1 | Out-String; L ($o.Substring([Math]::Max(0,$o.Length-1500))); L "exit=$LASTEXITCODE" }
Set-Content $log "TripoSR setup $(Get-Date)"
$d = Join-Path $root 'i23d'; $venv = Join-Path $d '.venv'; $uv = (Get-Command uv).Source
$env:UV_LINK_MODE = 'copy'
Run 'venv py3.12' $uv @('venv','--python','3.12',$venv)
$py = Join-Path $venv 'Scripts\python.exe'
Run 'torch cu128' $uv @('pip','install','--python',$py,'torch','torchvision','--index-url','https://download.pytorch.org/whl/cu128')
if (-not (Test-Path (Join-Path $d 'TripoSR'))) { Run 'clone TripoSR' 'git' @('clone','--depth','1','https://github.com/VAST-AI-Research/TripoSR',(Join-Path $d 'TripoSR')) }
Run 'deps' $uv @('pip','install','--python',$py,'omegaconf','pillow','einops','transformers','trimesh','huggingface_hub','imageio[ffmpeg]','xatlas','scikit-image','numpy<2.3','rembg','onnxruntime','safetensors')
# torchmcubes needs a CUDA/MSVC build on Windows; shim it with scikit-image marching cubes (CPU) - documented deviation
$shim = @'
import torch, numpy as np
from skimage import measure
def marching_cubes(vol, thresh):
    v = vol.detach().cpu().numpy()
    verts, faces, _, _ = measure.marching_cubes(v, level=float(thresh))
    return torch.from_numpy(verts.copy()).float(), torch.from_numpy(faces.copy()).long()
'@
Set-Content (Join-Path $d 'TripoSR\torchmcubes.py') $shim
Run 'import check' $py @('-c','import sys;sys.path.insert(0,r"' + (Join-Path $d 'TripoSR') + '");import torch;print(torch.__version__,torch.cuda.is_available(),torch.cuda.get_device_name(0));from tsr.system import TSR;print("tsr import ok")')
L 'SETUP DONE'
