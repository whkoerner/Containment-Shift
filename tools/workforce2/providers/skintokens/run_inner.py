"""Inner process: run SkinTokens demo.py once for one mesh and print one JSON line with measured peaks. Run with the provider venv python, cwd = SkinTokens repo."""
import sys, os, json, time, runpy, ctypes
if os.name == 'nt': import ctypes.wintypes as wt
sys.path.insert(0, os.getcwd())  # runpy.run_path does not add the script dir; demo.py imports src.*
t0 = time.time(); res = {"ok": False}
def peak_ws_mb():
    class PMC(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    p = PMC(); p.cb = ctypes.sizeof(PMC); ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(p), p.cb); return round(p.PeakWorkingSetSize / 2**20)
try:
    import torch
    inp, out = sys.argv[1], sys.argv[2]; extra = sys.argv[3:]
    sys.argv = ["demo.py", "--input", inp, "--output", out] + extra
    if torch.cuda.is_available(): torch.cuda.reset_peak_memory_stats()
    try: runpy.run_path("demo.py", run_name="__main__")
    except SystemExit as e:
        if e.code not in (0, None): raise
    res["ok"] = os.path.exists(out)
except BaseException as e:
    import traceback; res["error"] = (type(e).__name__ + ": " + str(e))[:400]; res["trace"] = traceback.format_exc()[-1200:]
res["seconds"] = round(time.time() - t0, 1)
try:
    res["torch_peak_allocated_mb"] = round(torch.cuda.max_memory_allocated() / 2**20); res["torch_peak_reserved_mb"] = round(torch.cuda.max_memory_reserved() / 2**20)
except Exception: pass
try: res["peak_working_set_mb"] = peak_ws_mb() if os.name == "nt" else __import__("resource").getrusage(__import__("resource").RUSAGE_SELF).ru_maxrss // 1024
except Exception: pass
print("RESULT_JSON " + json.dumps(res), flush=True)
