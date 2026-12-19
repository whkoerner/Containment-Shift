"""SkinTokens-specific gates 2-5 (called by ../gates.py inside the provider venv)."""
import os, sys, json, time, subprocess, pathlib, socket, threading, importlib.util

HERE = pathlib.Path(__file__).resolve().parent


def _setup(repo, args):
    os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"
    if args.cpu_shim: import runpy; runpy.run_path(str(HERE.parent / "cpu_shim" / "sitecustomize.py"))  # SANDBOX ONLY (by path: another sitecustomize may already be loaded)
    os.chdir(repo); sys.path.insert(0, str(repo))


def _rss_mb():
    try:
        if os.name == "nt":
            import ctypes, ctypes.wintypes as wt
            class PMC(ctypes.Structure):
                _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD)] + [(n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "a", "b", "c", "d", "PagefileUsage", "PeakPagefileUsage")]
            p = PMC(); p.cb = ctypes.sizeof(PMC); ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(p), p.cb); return round(p.PeakWorkingSetSize / 2**20)
        import resource; return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    except Exception: return None


def _attn_check(mod, device, dtype):
    import torch
    torch.manual_seed(0); q, k, v = (torch.randn(1, 24, 4, 16, device=device, dtype=dtype) for _ in range(3))  # (B, L, H, D)
    o, _ = mod.flash_attn_func(q, k, v)
    ref = torch.softmax((q.transpose(1, 2).float() @ k.transpose(1, 2).float().transpose(-1, -2)) / 16 ** 0.5, -1) @ v.transpose(1, 2).float()
    return float((o.float() - ref.transpose(1, 2)).abs().max())


def _port_free(port):
    with socket.socket() as s:
        s.settimeout(0.5); return s.connect_ex(("127.0.0.1", port)) != 0


def _kill_tree(p):
    if p.poll() is not None: return
    if os.name == "nt": subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        import signal
        try: os.killpg(os.getpgid(p.pid), signal.SIGTERM)
        except Exception: p.kill()


def _lan_exposed(port):
    """True if the helper also answers on this machine's network address (it must be loopback-only)."""
    try:
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.connect(("10.255.255.255", 1)); ip = u.getsockname()[0]; u.close()
    except Exception: return None
    if ip.startswith("127."): return None
    with socket.socket() as s:
        s.settimeout(0.5); return s.connect_ex((ip, port)) == 0


def helper_check(spec, repo, args):
    h = spec["helper"]
    if not _port_free(h["port"]): return {"ok": False, "error": "helper_port_busy:%d (a previous helper is still running)" % h["port"]}
    env = dict(os.environ); env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1,localhost"
    if args.cpu_shim: env["PYTHONPATH"] = str(HERE.parent / "cpu_shim")
    kw = {"creationflags": 0x00000200} if os.name == "nt" else {"preexec_fn": os.setsid}
    log = open(pathlib.Path(args.out) / "helper.log", "w", encoding="utf-8")
    p = subprocess.Popen([sys.executable] + h["cmd"], cwd=str(repo), env=env, stdout=log, stderr=subprocess.STDOUT, **kw); t0 = time.time()
    import requests  # same client the provider uses (honours NO_PROXY)
    try:
        while time.time() - t0 < 60:
            if p.poll() is not None: break
            try:
                requests.get("http://%s:%d%s" % (h["host"], h["port"], h["ping"]), timeout=1)
                return {"ok": True, "seconds": round(time.time() - t0, 1), "lan_exposed": _lan_exposed(h["port"])}
            except Exception: time.sleep(0.5)
        log.flush(); tail = open(pathlib.Path(args.out) / "helper.log", encoding="utf-8", errors="replace").read()[-800:]
        return {"ok": False, "error": "helper_unreachable (exit %s): %s" % (p.poll(), tail)}
    finally:
        _kill_tree(p); log.close()


def gate2(spec, repo, args, out):
    _setup(repo, args); d = {}
    import torch
    t0 = time.time()
    import src.model.tokenrig as tr, src.model.skin_vae_model as sv
    has_fa = importlib.util.find_spec("flash_attn") is not None; d["flash_attn_installed"] = has_fa; d["import_s"] = round(time.time() - t0, 1)
    d["attn_err_tokenrig"] = _attn_check(tr, "cpu", torch.float32); d["attn_err_skin_vae"] = _attn_check(sv, "cpu", torch.float32)
    if max(d["attn_err_tokenrig"], d["attn_err_skin_vae"]) > 1e-4: out("fail", error="attention fallback numerically wrong (max err %.2e)" % max(d["attn_err_tokenrig"], d["attn_err_skin_vae"]), **d)
    from src.server.spec import get_model
    t1 = time.time(); model = get_model(spec["checkpoints"][0]["path"], None, device="cpu"); d["load_s"] = round(time.time() - t1, 1)  # sequential: load on CPU first
    impl = getattr(model.transformer.config, "_attn_implementation", None); d["transformers_attn_impl"] = impl
    if not has_fa and impl != "sdpa": out("fail", error="FlashAttention2 has been toggled on (attn_implementation=%s without flash-attn)" % impl, **d)
    d["params_m"] = round(sum(p.numel() for p in model.parameters()) / 1e6, 1); d["dtypes"] = sorted({str(p.dtype) for p in model.parameters()})
    d["peak_rss_mb"] = _rss_mb(); del model
    hc = helper_check(spec, repo, args); d["helper"] = hc
    if not hc["ok"]: out("fail", error=hc["error"], **d)
    if hc.get("lan_exposed"): out("fail", error="helper_exposed: the provider helper answers on the network address, not only on 127.0.0.1", **d)
    out("pass", **d)


def gate3(spec, repo, args, out):
    if args.cpu_shim: out("skipped", note="no GPU in the sandbox; gate 3 only runs on the laptop")
    _setup(repo, args); d = {}
    import torch
    if not torch.cuda.is_available(): out("fail", error="torch_cuda_unavailable", **d)
    torch.cuda.reset_peak_memory_stats(); free0, total = torch.cuda.mem_get_info(); d["gpu_free_before_mb"] = free0 // 2**20; d["gpu_total_mb"] = total // 2**20
    import src.model.tokenrig as tr, src.model.skin_vae_model as sv
    d["attn_err_tokenrig_bf16_cuda"] = _attn_check(tr, "cuda", torch.bfloat16); d["attn_err_skin_vae_bf16_cuda"] = _attn_check(sv, "cuda", torch.bfloat16)
    if max(d["attn_err_tokenrig_bf16_cuda"], d["attn_err_skin_vae_bf16_cuda"]) > 5e-2: out("fail", error="GPU attention numerically wrong", **d)
    from src.server.spec import get_model
    t0 = time.time(); model = get_model(spec["checkpoints"][0]["path"], None, device="cpu"); model = model.to("cuda"); torch.cuda.synchronize()
    d["to_gpu_s"] = round(time.time() - t0, 1); d["weights_on_gpu_mb"] = torch.cuda.memory_allocated() // 2**20; d["peak_allocated_mb"] = torch.cuda.max_memory_allocated() // 2**20
    del model; torch.cuda.empty_cache(); d["after_free_mb"] = torch.cuda.mem_get_info()[0] // 2**20; d["peak_rss_mb"] = _rss_mb()
    out("pass", **d)


def _smi():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,temperature.gpu,power.draw", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.strip().split(",")
        return [float(x) for x in o]
    except Exception: return None


def gate_inference(spec, repo, args, out):
    mesh = pathlib.Path(args.mesh).resolve(); o = pathlib.Path(args.out) / (mesh.stem + ".rigged.glb"); d = {"mesh": str(mesh), "output": str(o)}
    if not mesh.exists(): out("fail", error="input mesh missing: %s" % mesh, **d)
    if not _port_free(spec["helper"]["port"]): out("fail", error="helper_port_busy:%d" % spec["helper"]["port"], **d)
    env = dict(os.environ); env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1,localhost"
    if args.cpu_shim: env["PYTHONPATH"] = str(HERE.parent / "cpu_shim")
    base = _smi(); peak = [base[0] if base else 0, 0, 0]; stop = threading.Event()
    def sample():
        while not stop.is_set():
            s = _smi()
            if s: peak[0] = max(peak[0], s[0]); peak[1] = max(peak[1], s[1]); peak[2] = max(peak[2], s[2])
            time.sleep(0.5)
    th = threading.Thread(target=sample, daemon=True); th.start(); t0 = time.time()
    tmo = spec["gate_timeouts_s"]["inference_cpu" if args.cpu_shim else "inference_gpu"]
    log = pathlib.Path(args.out) / (mesh.stem + ".inference.log")
    try:
        with open(log, "w", encoding="utf-8") as lf:
            p = subprocess.run([sys.executable, str(HERE / "run_inner.py"), str(mesh), str(o)], cwd=str(repo), env=env, stdout=subprocess.PIPE, stderr=lf, text=True, timeout=tmo)
    except subprocess.TimeoutExpired:
        stop.set(); out("fail", error="gate_timeout after %ds" % tmo, **d)
    stop.set(); th.join(2); time.sleep(3); after = _smi()
    res = {}
    for line in p.stdout.splitlines():
        if line.startswith("RESULT_JSON "): res = json.loads(line[12:])
    d.update({"wall_s": round(time.time() - t0, 1), "exit_code": p.returncode, "gpu_used_before_mb": base[0] if base else None, "gpu_used_peak_mb": peak[0],
              "gpu_peak_delta_mb": round(peak[0] - (base[0] if base else 0)), "gpu_used_after_mb": after[0] if after else None, "max_temp_c": peak[1], "max_power_w": peak[2], **{k: v for k, v in res.items() if k != "trace"}})
    if after and base: d["gpu_recovered"] = after[0] <= base[0] + 300
    if not res.get("ok"):
        tail = open(log, encoding="utf-8", errors="replace").read()[-3000:]
        out("fail", error=(res.get("error") or "") + "\n" + (res.get("trace") or "") + "\n" + tail, **d)
    out("pass", **d)
