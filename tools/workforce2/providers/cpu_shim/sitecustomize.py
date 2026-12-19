# SANDBOX ONLY: maps CUDA to CPU so provider pipelines can be smoke-tested on a machine without a GPU. Never used for hardware results.
# sandbox only: run SkinTokens demo.py on CPU by mapping 'cuda' -> 'cpu' (to surface pipeline errors without a GPU)
import sys, os, runpy, torch
def _m(a): return "cpu" if (isinstance(a, str) and a.startswith("cuda")) or (isinstance(a, torch.device) and a.type == "cuda") else a
_tt, _mt = torch.Tensor.to, torch.nn.Module.to
torch.Tensor.to = lambda self, *a, **k: _tt(self, *[_m(x) for x in a], **{kk: _m(v) for kk, v in k.items()})
torch.nn.Module.to = lambda self, *a, **k: _mt(self, *[_m(x) for x in a], **{kk: _m(v) for kk, v in k.items()})
torch.Tensor.cuda = lambda self, *a, **k: self; torch.nn.Module.cuda = lambda self, *a, **k: self
torch.cuda.get_device_name = lambda *a, **k: "CPU-SHIM"; torch.cuda.is_available = lambda: False
_ac = torch.autocast
class _CpuAutocast(_ac):
    def __init__(self, device_type="cuda", *a, **k):
        super().__init__("cpu" if device_type == "cuda" else device_type, *a, **k)
torch.autocast = _CpuAutocast
try:
    import torch.amp as _amp; _amp.autocast = _CpuAutocast
except Exception: pass
