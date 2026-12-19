"""Containment Shift - Asset Studio.

A local control application for the existing Workforce 2.0 worker. Python standard library only (no new dependencies).
It serves a single-page interface on 127.0.0.1 and opens it in a standalone Microsoft Edge app window.

Design rules (see STUDIO.md):
- The worker stays an independent background process. This app starts/pauses/stops it with the SAME tested scripts and
  control files (Start-Workforce.ps1, Stop-Workforce.ps1, control/PAUSE, control/STOP). Closing the app never stops it.
- One task database: <workspace>/tasks.db (wfdb). No second database.
- Approvals are hash-bound and written only after an explicit owner action in the UI (typed concept ID / typed batch phrase).
- The server listens on 127.0.0.1 only, checks the Host and Origin headers and requires a per-launch token on every API call.

    python server.py            start (or reuse) the server and open the window
    python server.py --no-window
"""
import sys, os, json, time, re, threading, secrets, shutil, subprocess, pathlib, zipfile, hashlib, urllib.request, urllib.parse, traceback, argparse, ctypes, base64
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

STUDIO = pathlib.Path(__file__).resolve().parent
WF = STUDIO.parent
sys.path.insert(0, str(WF / "app")); sys.path.insert(0, str(WF / "blender"))
import concepts, assetmgmt, dimparse, rigmodules, expbuild, wfdb, supervisor  # noqa: E402
from worker import pid_alive, gpu_stats, ram_free_mb  # noqa: E402  (pure functions; importing does not start a worker)
import hybrid  # noqa: E402
import comfy  # noqa: E402
ENGINES = ("auto", "modify", "parametric", "comfy_i2m", "comfy_mv", "hybrid")

IS_WIN = os.name == "nt"
NOWIN = 0x08000000 if IS_WIN else 0
PORT = int(os.environ.get("STUDIO_PORT", "8765"))
STATE = STUDIO / "state"; STATE.mkdir(exist_ok=True)
CONFIG = pathlib.Path(os.environ.get("STUDIO_CONFIG", str(WF / "config.json")))
TOKEN = secrets.token_urlsafe(24)
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
TXT_EXT = (".txt", ".md", ".markdown")
LAST_REQ = [time.time()]
JOBS = {}
LOCK = threading.Lock()


# ------------------------------------------------------------------ config
def cfg():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def save_cfg(c):
    bak = STATE / "config-backups"; bak.mkdir(exist_ok=True)
    shutil.copy2(CONFIG, bak / ("config-%s.json" % time.strftime("%Y%m%d-%H%M%S")))
    for old in sorted(bak.iterdir())[:-10]: old.unlink()
    tmp = CONFIG.with_suffix(".tmp"); tmp.write_text(json.dumps(c, indent=2), encoding="utf-8"); os.replace(tmp, CONFIG)


def ws(): return pathlib.Path(cfg()["workspace"])
def croot(): return pathlib.Path(cfg()["concepts_root"])
def inbox(): d = ws() / "Inbox"; d.mkdir(parents=True, exist_ok=True); return d
def db(): return wfdb.DB(str(ws() / "tasks.db"))


def _ctx():
    """Live facts the asset manager needs for dependency protection (read fresh on every operation)."""
    ctx = {"active_tasks": [], "game_assets": [], "scan_dirs": [], "scan_kinds": {}}
    try:
        for r in db().all():
            if r["state"] in ("pending", "running", "validating", "repairing", "held"):
                ctx["active_tasks"].append({"id": r["id"], "concept_id": r.get("concept_id"), "rev_dir": r.get("rev_dir"), "outdir": r.get("outdir"), "state": r["state"]})
    except Exception: pass
    pg = ws() / "playground_assets.json"; pg2 = WF / "production" / "playground_assets.json"
    for f in (pg, pg2):
        if f.exists():
            try:
                for a in json.loads(f.read_text(encoding="utf-8-sig")): ctx["game_assets"].append(str(a.get("id") or a.get("name") or ""))
            except Exception: pass
    rv = ws() / "awaiting_review"
    for it in (rv.iterdir() if rv.exists() else []):
        try:
            own = json.loads((it / "owner_review.json").read_text(encoding="utf-8"))
            if any(isinstance(v, dict) and v.get("decision") == "accept" for v in own.values()) and (it / "asset_record.json").exists():
                if (json.loads((it / "asset_record.json").read_text(encoding="utf-8")).get("status") or "").lower().startswith("accepted"): ctx["game_assets"].append(it.name)
        except Exception: pass
    jd = ws() / "jobs"
    if jd.exists(): ctx["scan_dirs"].append(str(jd))
    home = pathlib.Path(os.path.expanduser("~")) / "Desktop" / "Containment Shift"
    for sub in ("_unity/projects",):
        u = home / sub
        if u.exists():
            for pr in u.iterdir():
                a = pr / "Assets" / "ContainmentShift"
                if a.exists(): ctx["scan_dirs"].append(str(a)); ctx["scan_kinds"][str(a)] = "Unity project content"
    for f in (pg, pg2):
        if f.exists(): ctx["scan_dirs"].append(str(f))
    return ctx


def amgr():
    extra = {}
    c = cfg(); home = pathlib.Path(os.path.expanduser("~"))
    for cand in (c.get("ollama_models"), os.environ.get("OLLAMA_MODELS"), str(home / ".ollama" / "models"), str(WF / "ollama-models")):
        if cand and pathlib.Path(cand).exists(): extra["ai_models"] = pathlib.Path(cand); break
    cr = (c.get("comfyui") or {}).get("root")
    if cr and (pathlib.Path(cr) / "ComfyUI" / "models").exists() and "ai_models" not in extra: extra["ai_models"] = pathlib.Path(cr) / "ComfyUI" / "models"
    ub = home / "Desktop" / "Containment Shift"
    if ub.exists(): extra["unity_builds"] = ub / "Builds"
    return assetmgmt.Manager(ws(), croot(), ctx=_ctx, extra_roots=extra)


def lib_root():
    c = cfg(); p = c.get("library_root") or str(WF / "production-library")
    return pathlib.Path(p)


# Settings the owner may change, with safe bounds. Hardware protections can be tightened, never removed.
BOUNDS = {"max_hours": (0.05, 24), "candidate_variants": (1, 6), "max_repair_attempts": (0, 8), "max_tasks_per_run": (0, 1000),
          "supervisor_interval_min": (15, 1440), "live_step_delay_s": (0, 10), "blender_timeout_s": (60, 1800), "max_triangles": (500, 200000)}
LIMIT_BOUNDS = {"gpu_temp_pause_c": (55, 87), "min_free_ram_mb": (1500, 30000), "min_free_disk_gb": (5, 2000), "max_vram_mib": (2000, 11800), "max_output_gb": (0, 2000)}
VIEW_MODES = ("live", "preview", "background")
DEFAULTS = {"view_mode": "preview", "exit_when_queue_empty": True, "live_step_delay_s": 0.6, "max_tasks_per_run": 0, "studio": {"supervisor_auto": False}}


def apply_settings(new):
    c = cfg(); errs = []
    for k, (lo, hi) in BOUNDS.items():
        if k in new:
            try:
                v = float(new[k]); v = int(v) if k not in ("max_hours", "live_step_delay_s") else v
                if not lo <= v <= hi: raise ValueError
                c[k] = v
            except (TypeError, ValueError):
                errs.append("%s must be between %s and %s" % (k, lo, hi))
    for k, (lo, hi) in LIMIT_BOUNDS.items():
        if k in (new.get("limits") or {}):
            try:
                v = float(new["limits"][k]); v = int(v) if k != "max_output_gb" else v
                if not lo <= v <= hi: raise ValueError
                c.setdefault("limits", {})[k] = v
            except (TypeError, ValueError):
                errs.append("limits.%s must be between %s and %s (hardware protections cannot be disabled)" % (k, lo, hi))
    if "view_mode" in new:
        if new["view_mode"] in VIEW_MODES: c["view_mode"] = new["view_mode"]
        else: errs.append("view_mode must be one of %s" % (VIEW_MODES,))
    if "quality_profile" in new:
        if new["quality_profile"] in ("fast", "balanced", "quality", "maximum"): c["quality_profile"] = new["quality_profile"]
        else: errs.append("quality_profile must be fast, balanced, quality or maximum")
    if "max_generation_attempts" in new:
        try:
            v = int(new["max_generation_attempts"])
            if not 0 <= v <= 60: raise ValueError
            c.setdefault("comfyui", {})["max_generation_attempts"] = v  # 0 = use the profile's budget
        except (TypeError, ValueError): errs.append("max_generation_attempts must be 0..60")
    if "engine" in new:
        if new["engine"] in ENGINES: c["engine"] = new["engine"]
        else: errs.append("engine must be one of %s" % (ENGINES,))
    if "exit_when_queue_empty" in new: c["exit_when_queue_empty"] = bool(new["exit_when_queue_empty"])
    if "model" in new and new["model"]:
        if not re.fullmatch(r"[\w.:\-/]{1,80}", new["model"]): errs.append("bad model name")
        else: c.setdefault("models", {}); c["models"]["vision"] = c["models"]["planner"] = new["model"]
    if "studio" in new:
        st = c.setdefault("studio", {})
        if "supervisor_auto" in new["studio"]: st["supervisor_auto"] = bool(new["studio"]["supervisor_auto"])
    if errs: return False, errs
    save_cfg(c); return True, c


# ------------------------------------------------------------------ processes (Windows: tested PowerShell controls)
def run_ps(script, *args, timeout=90):
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(WF / script)] + [str(a) for a in args]
    # Output goes to a FILE, not a pipe: Start-Process children (worker, private Ollama) inherit handles, and an inherited pipe
    # kept communicate() waiting until the worker exited (Windows acceptance P3-P5 timeouts, 2026-12-18).
    import tempfile
    with tempfile.TemporaryFile(mode="w+b") as f:
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=timeout, creationflags=NOWIN)
        f.seek(0); out = f.read().decode("utf-8", "replace")
    return p.returncode, out[-2000:]


def worker_pid():
    pf = ws() / "control" / "worker.pid"
    try:
        pid = int(pf.read_text().strip())
        return pid if pid_alive(pid) else None
    except Exception:
        return None


def read_status():
    try: return json.loads((ws() / "control" / "status.json").read_text(encoding="utf-8"))
    except Exception: return {}


def worker_state():
    pid = worker_pid(); ctl = ws() / "control"; st = read_status()
    paused = (ctl / "PAUSE").exists(); stopping = (ctl / "STOP").exists()
    if not pid: state = "stopped"
    elif stopping: state = "stopping"
    elif paused: state = "paused"
    else: state = "running"
    return {"state": state, "pid": pid, "paused_flag": paused, "stop_flag": stopping, "status": st,
            "elapsed_s": round(time.time() - st["started"]) if pid and st.get("started") else None}


def ollama_up(url, timeout=2):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/version", timeout=timeout) as r: return json.loads(r.read()).get("version")
    except Exception:
        return None


def ensure_private_ollama():
    c = cfg()
    if ollama_up(c["ollama_url"]): return True, "running"
    if IS_WIN:
        rc, out = run_ps("Start-Workforce.ps1", "-Config", CONFIG, "-OllamaOnly", timeout=60)
        return bool(ollama_up(c["ollama_url"], 4)), out
    return False, "private Ollama not reachable"


def worker_action(action):
    c = cfg(); ctl = ws() / "control"; ctl.mkdir(parents=True, exist_ok=True)
    before = worker_state()
    if action == "start":
        okd, why = amgr().can_start_production()
        if not okd: return False, why
        if before["state"] != "stopped" and not (before["state"] == "stopping"):
            return False, "worker already running (pid %s)" % before["pid"]
        if IS_WIN:
            rc, out = run_ps("Start-Workforce.ps1", "-Config", CONFIG, timeout=90)
        else:  # sandbox / non-Windows equivalent of Start-Workforce.ps1
            for f in ("STOP", "PAUSE"): (ctl / f).unlink(missing_ok=True)
            subprocess.Popen([sys.executable, "-u", str(WF / "app" / "worker.py"), "--config", str(CONFIG)], stdout=open(ws() / "logs" / "worker.stdout.log", "a"),
                             stderr=subprocess.STDOUT, start_new_session=True); out = "started"
        for _ in range(40):
            if worker_pid(): break
            time.sleep(0.5)
        return bool(worker_pid()), out
    if action == "pause":
        (ctl / "PAUSE").touch(); return True, "pause flag set; active work pauses at the next safe step"
    if action == "resume":
        (ctl / "PAUSE").unlink(missing_ok=True); return True, "resumed"
    if action == "stop":
        (ctl / "STOP").touch(); return True, "safe stop requested; the worker finishes its current step and exits"
    if action == "emergency":
        if IS_WIN:
            rc, out = run_ps("Stop-Workforce.ps1", "-Config", CONFIG, "-Emergency")
            rc2, out2 = run_ps("Stop-Workforce.ps1", "-Config", CONFIG, "-StopOllama"); out += "\n" + out2
        else:
            pid = worker_pid(); out = "no worker"
            if pid:
                import signal
                try: os.killpg(os.getpgid(pid), signal.SIGKILL)
                except Exception: os.kill(pid, signal.SIGKILL)
                (ctl / "worker.pid").unlink(missing_ok=True); out = "killed %d" % pid
        try: out += "\ncomfyui: " + str(comfy.ComfyServer(cfg().get("comfyui") or {}).stop())  # own ComfyUI only
        except Exception as e: out += "\ncomfyui stop failed: %r" % e
        time.sleep(1)
        return worker_pid() is None, out
    if action == "stop_ollama":
        if worker_pid(): return False, "stop the worker first"
        if IS_WIN: rc, out = run_ps("Stop-Workforce.ps1", "-Config", CONFIG, "-StopOllama"); return True, out
        return True, "n/a"
    return False, "unknown action"


# ------------------------------------------------------------------ Windows process list (for monitoring workforce-owned Blender)
def process_table():
    if not IS_WIN: return []
    from ctypes import wintypes
    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                    ("mod", wintypes.DWORD), ("threads", wintypes.DWORD), ("ppid", wintypes.DWORD), ("prio", ctypes.c_long), ("flags", wintypes.DWORD), ("exe", ctypes.c_wchar * 260)]
    k = ctypes.windll.kernel32; snap = k.CreateToolhelp32Snapshot(2, 0); out = []
    e = PE(); e.dwSize = ctypes.sizeof(PE)
    if k.Process32FirstW(snap, ctypes.byref(e)):
        while True:
            out.append((e.pid, e.ppid, e.exe))
            if not k.Process32NextW(snap, ctypes.byref(e)): break
    k.CloseHandle(snap); return out


def blender_status():
    procs = process_table(); wp = worker_pid()
    all_b = [p for p in procs if p[2].lower().startswith("blender")]
    owned = [p[0] for p in all_b if wp and p[1] == wp]
    return {"exe": cfg()["blender_exe"], "installed": pathlib.Path(cfg()["blender_exe"]).exists(), "blender_processes": len(all_b), "workforce_blender_pids": owned}


def comfy_status():
    c = cfg(); cc = c.get("comfyui") or {}; srv = comfy.ComfyServer(cc)
    port = int(cc.get("port", 8188)); up = False
    if cc.get("enabled") and srv.installed():
        try: up = comfy.Comfy("http://127.0.0.1:%d" % port, timeout=2).alive()
        except Exception: up = False
    st = (worker_state() or {}).get("status") or {}
    return {"enabled": bool(cc.get("enabled")), "installed": srv.installed(), "running": up, "url": "http://127.0.0.1:%d" % port, "listening": "127.0.0.1 only; API/paid nodes disabled",
            "engine": c.get("engine", "auto"), "engines": list(ENGINES),
            "current": {k: st.get(k) for k in ("engine", "profile", "attempt", "max_attempts", "best", "reference", "seed", "workflow", "node", "progress", "model", "gpu_used_mib", "run_dir") if st.get(k) is not None}}


def comfy_action(action):
    cc = cfg().get("comfyui") or {}; srv = comfy.ComfyServer(cc)
    if not (cc.get("enabled") and srv.installed()): return False, "ComfyUI is not installed/enabled (run launcher 22)"
    if action == "open":
        srv.start()  # localhost-only, --disable-api-nodes; idempotent attach if already up
        url = "http://127.0.0.1:%d" % int(cc.get("port", 8188))
        if IS_WIN: os.startfile(url)
        return True, "ComfyUI is running at " + url
    if action == "stop": return True, srv.stop()  # only the pid this workforce started, verified by exe path
    return False, "unknown action"


def gpu_full():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=8, creationflags=NOWIN).stdout.strip().splitlines()[0]
        n, u, t, mu, mt = [x.strip() for x in o.split(",")]
        return {"name": n, "util_pct": int(u), "temp_c": int(t), "vram_used_mib": int(mu), "vram_total_mib": int(mt)}
    except Exception as e:
        return {"error": "nvidia-smi unavailable: %r" % e}


def ram_total_mb():
    try:
        class MS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong),
                        ("av", ctypes.c_ulonglong), ("x1", ctypes.c_ulonglong), ("x2", ctypes.c_ulonglong), ("x3", ctypes.c_ulonglong)]
        m = MS(); m.l = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return int(m.tp / 1048576)
    except Exception:
        try:
            for ln in open("/proc/meminfo"):
                if ln.startswith("MemTotal"): return int(ln.split()[1]) // 1024
        except Exception: return None


def _version_file():
    try: return json.loads((WF / "VERSION.json").read_text(encoding="utf-8"))
    except Exception: return {}
_RUNNING_VERSION = _version_file()  # captured at process start: tells whether the running code is older than what is installed on disk


try:  # per-launch token for the supported local automation client (app/studio_client.py); same user, localhost only, replaced on every restart
    (WF / "reports" / ".studio-token").write_text(TOKEN, encoding="utf-8")
except Exception: pass
try:  # startup stamp: durable evidence of which code this process actually runs (read by humans and by acceptance tests)
    _sp = WF / "reports" / "studio-startup.json"; _sp.parent.mkdir(parents=True, exist_ok=True)
    _sp.write_text(json.dumps({"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "pid": os.getpid(), "version": _RUNNING_VERSION, "python": sys.version.split()[0], "port": PORT}, indent=1), encoding="utf-8")
except Exception: pass

def app_health(c):
    """Application version + dependency health. Everything here is measured on the machine the server runs on."""
    disk = _version_file(); run = _RUNNING_VERSION; cc = c.get("comfyui") or {}
    ck = None
    try:
        base = pathlib.Path(cc.get("root") or "")
        ck = (base / "portable" / "ComfyUI_windows_portable" / "ComfyUI" / "models" / "checkpoints" / "sd_xl_base_1.0.safetensors").exists() if str(base) else None
    except Exception: ck = None
    mods = {}
    for m in ("character_stage", "comfy_worker", "worker"):
        try: __import__(m); mods[m] = "importable"
        except Exception as e: mods[m] = "import error: %r" % e
    return {"commit_running": run.get("commit"), "commit_on_disk": disk.get("commit"), "branch": disk.get("branch"), "deployed_at": disk.get("deployed_at"),
            "restart_required": bool(disk.get("commit") and run.get("commit") != disk.get("commit")), "version_file_present": bool(disk),
            "rigging_enabled": bool((c.get("rigging") or {}).get("enabled")), "sdxl_checkpoint_present": ck, "modules": mods,
            "rollback": disk.get("rollback_dir")}



def monitor():
    c = cfg(); d = db(); counts = d.counts(); w = worker_state()
    private_v = ollama_up(c["ollama_url"]); loaded = []
    if private_v:
        try:
            with urllib.request.urlopen(c["ollama_url"] + "/api/ps", timeout=3) as r: loaded = [m["name"] for m in json.loads(r.read()).get("models", [])]
        except Exception: pass
    return {"worker": w, "gpu": gpu_full(), "ram": {"free_mb": ram_free_mb(), "total_mb": ram_total_mb()},
            "disk": {"free_gb": round(shutil.disk_usage(c["workspace"]).free / 1e9, 1)},
            "ollama": {"private_url": c["ollama_url"], "private_version": private_v, "loaded_models": loaded, "user_instance_up": bool(ollama_up("http://127.0.0.1:11434", 1))},
            "model": c["models"]["planner"], "blender": blender_status(), "comfyui": comfy_status(), "app": app_health(c), "counts": counts,
            "tasks_awaiting_review": counts.get("awaiting_review", 0), "tasks_failed": counts.get("failed", 0),
            "tasks_completed": counts.get("completed", 0) + counts.get("awaiting_review", 0), "limits": c.get("limits"), "max_hours": c["max_hours"]}


# ------------------------------------------------------------------ live progress panel
STAGE_ORDER_HINT = ["unloading language models", "preparing reference", "ComfyUI", "Blender refinement", "reference comparison", "packaging"]


def progress_view():
    """One place for the 'what is it doing right now' panel: current job, candidate/attempt, stage, completed stages with durations, elapsed,
    warnings and recent log lines. Percentages are only reported when something measured them (ComfyUI sampling progress, attempts done);
    otherwise `percent` is null and the UI shows an indeterminate indicator."""
    w = worker_state(); st = w.get("status") or {}; tid = st.get("task_id")
    out = {"worker": w["state"], "stage": st.get("stage"), "task_id": tid, "concept_id": st.get("concept_id"), "view_mode": st.get("view_mode"),
           "attempt": st.get("attempt"), "max_attempts": st.get("max_attempts"), "profile": st.get("profile"), "reference": st.get("reference"),
           "seed": st.get("seed"), "engine": st.get("engine"), "best": st.get("best"), "stage_elapsed_s": round(time.time() - st["since"]) if st.get("since") else None,
           "worker_elapsed_s": w.get("elapsed_s"), "percent": None, "percent_basis": None, "stages_done": [], "attempts": [], "warnings": [], "log": [], "cancelable": False}
    p = st.get("progress")
    if isinstance(p, (int, float)) and 0 <= p <= 1.0001: out["percent"] = round(min(1.0, p) * 100); out["percent_basis"] = "ComfyUI sampling progress for this attempt"
    elif isinstance(p, (int, float)) and 1 < p <= 100: out["percent"] = round(p); out["percent_basis"] = "ComfyUI sampling progress for this attempt"
    if tid:
        try:
            d = db(); t = d.get(tid) or {}; out["task_state"] = t.get("state"); out["task_kind"] = t.get("kind")
            hist = [h for h in reversed(d.history(tid, 400)) if h["event"] == "stage"]
            # only the current execution: stages since the latest transition to 'running'
            allh = list(reversed(d.history(tid, 400))); start = 0
            for i, h in enumerate(allh):
                if h["event"] == "running": start = i
            seq = [h for h in allh[start:] if h["event"] == "stage"]
            done = []
            for a, b in zip(seq, seq[1:]):
                done.append({"stage": a["detail"], "seconds": round(b["ts"] - a["ts"])})
            # compress consecutive duplicates (ComfyUI node updates) into one line with the summed time
            comp = []
            for x in done:
                if comp and comp[-1]["stage"].split(":")[0] == x["stage"].split(":")[0] and x["stage"].startswith("ComfyUI"): comp[-1]["seconds"] += x["seconds"]; comp[-1]["stage"] = "ComfyUI generation"
                else: comp.append(dict(x))
            out["stages_done"] = comp[-14:]
            out["task_elapsed_s"] = round(time.time() - allh[start]["ts"]) if allh else None
            out["cancelable"] = out["worker"] in ("running", "paused") and t.get("state") in ("running", "validating", "repairing")
        except Exception as e:
            out["progress_error"] = repr(e)[:150]
    rd = st.get("run_dir")
    try:
        if rd and (pathlib.Path(rd) / "attempts_index.json").exists():
            ai = json.loads((pathlib.Path(rd) / "attempts_index.json").read_text(encoding="utf-8"))
            for a in ai.get("attempts", []):
                out["attempts"].append({"attempt": a.get("attempt"), "reference": a.get("reference"), "seed": a.get("seed"), "status": a.get("status"), "score": a.get("score"),
                                        "dims_rel_err": a.get("dims_rel_err"), "tris": a.get("tris"), "gen_seconds": a.get("gen_seconds"), "warnings": (a.get("warnings") or [])[:2]})
            done_n = sum(1 for a in ai.get("attempts", []) if a.get("status") not in ("generating",)); mx = st.get("max_attempts") or ai.get("budget", {}).get("attempts")
            if out["percent"] is None and mx: out["attempts_done"] = done_n; out["attempts_total"] = mx
    except Exception:
        pass
    try:
        lines = (ws() / "logs" / "worker.log").read_text(encoding="utf-8", errors="replace").splitlines()[-400:]
        out["log"] = [l[-220:] for l in lines[-25:] if " RES " not in l]
        out["warnings"] = [l[-220:] for l in lines if re.search(r"WARN|FAIL|failed|error|timeout|PAUSED|retry|restarting", l, re.I) and " RES " not in l][-8:]
    except OSError:
        pass
    return out


def cancel_task(tid):
    ctl = ws() / "control"; ctl.mkdir(parents=True, exist_ok=True)
    w = worker_state(); st = (w.get("status") or {})
    if w["state"] == "stopped": return False, "the worker is not running, nothing to cancel"
    if str(st.get("task_id")) != str(tid): return False, "task %s is not the one currently running" % tid
    (ctl / "CANCEL").write_text(str(tid)); return True, "cancel requested: the current attempt is stopped as soon as it is safe; candidates already produced are kept"


# ------------------------------------------------------------------ files
def safe_name(n):
    n = re.sub(r"[^\w.\- ]+", "_", n).strip(" .")
    return (n or "file")[:120]


def safe_rel(rel):
    parts = [safe_name(p) for p in re.split(r"[\\/]+", rel) if p not in ("", ".", "..")]
    return pathlib.Path(*parts) if parts else pathlib.Path("file")


def allowed_roots():
    r = [ws().resolve(), STUDIO / "ui"]
    if lib_root().exists(): r.append(lib_root().resolve())
    return r


def resolve_allowed(p):
    try: rp = pathlib.Path(p).resolve()
    except Exception: return None
    for root in allowed_roots():
        try: rp.relative_to(root); return rp
        except ValueError: continue
    return None


def kind_of(name):
    e = pathlib.Path(name).suffix.lower()
    if e in IMG_EXT: return "image"
    if e in TXT_EXT: return "text"
    if e == ".json": return "json"
    if e == ".zip": return "zip"
    return "other"


def extract_zip(zp, dest):
    """Safe ZIP extraction: no absolute paths or '..', bounded count and size."""
    out = []
    with zipfile.ZipFile(zp) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > 2000: raise ValueError("zip has too many files")
        if sum(i.file_size for i in infos) > 2_000_000_000: raise ValueError("zip too large when extracted")
        for i in infos:
            rel = safe_rel(i.filename)
            if rel.parts and rel.parts[0] in ("__MACOSX",): continue
            t = dest / rel; t.parent.mkdir(parents=True, exist_ok=True)
            with z.open(i) as src, open(t, "wb") as dst: shutil.copyfileobj(src, dst)
            out.append(t)
    return out


# ------------------------------------------------------------------ import & grouping
VIEW_WORDS = r"(front|side|rear|back|left|right|top|bottom|three[ _-]?quarter|3q|3-4|34|perspective|persp|iso|isometric|view|angle|closeup|close|detail|ref|reference|turnaround|orthographic|ortho|copy)"


def norm_stem(stem):
    s = stem.lower()
    s = re.sub(r"\b" + VIEW_WORDS + r"\b", " ", re.sub(r"[_\-.]+", " ", s))
    s = re.sub(r"\b(v|rev|r)?\d+\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


GENERIC = re.compile(r"^(chatgpt image|image|img|dall e|screenshot|untitled|download|pasted|photo|generated image)\b.*")


def list_batch(batch):
    d = inbox() / safe_name(batch)
    if not d.exists(): return []
    files = []
    for p in sorted(d.rglob("*")):
        if p.is_dir() or "_originals" in p.relative_to(d).parts: continue
        rel = p.relative_to(d).as_posix()
        files.append({"rel": rel, "kind": kind_of(p.name), "size": p.stat().st_size, "path": str(p), "derived": p.name.endswith(".webp.png")})
    return files


def suggest_groups(batch, mode):
    files = [f for f in list_batch(batch) if f["kind"] in ("image", "text", "json") and not (f["kind"] == "image" and f["rel"].lower().endswith(".webp"))]
    imgs = [f for f in files if f["kind"] == "image"]; other = [f for f in files if f["kind"] != "image"]
    note = ""
    if mode == "one":
        return [{"files": [f["rel"] for f in files], "why": "you chose: multiple views of one asset"}], note
    groups = {}
    folders = {pathlib.PurePosixPath(f["rel"]).parent.as_posix() for f in files}
    if mode == "auto" and len(folders) > 1:
        for f in files: groups.setdefault("dir:" + pathlib.PurePosixPath(f["rel"]).parent.as_posix(), []).append(f["rel"])
        return [{"files": v, "why": "same folder (%s)" % k[4:]} for k, v in groups.items()], "grouped by folder"
    if mode == "independent":
        for f in imgs: groups[f["rel"]] = [f["rel"]]
    else:
        generic = 0
        for f in imgs:
            st = norm_stem(pathlib.PurePosixPath(f["rel"]).stem)
            if not st or GENERIC.match(st): generic += 1; st = "single:" + f["rel"]
            groups.setdefault(st, []).append(f["rel"])
        if generic: note = "%d image(s) have generic names (e.g. ChatGPT downloads); kept separate. Use 'Ask Ollama' or regroup by hand if they show the same asset." % generic
    # attach text/json by matching stem, else to the only group, else leave as its own group for the owner to assign
    for f in other:
        st = norm_stem(pathlib.PurePosixPath(f["rel"]).stem); hit = None
        for k, v in groups.items():
            if any(norm_stem(pathlib.PurePosixPath(x).stem) == st for x in v) or k == st: hit = k; break
        if hit is None and len(groups) == 1: hit = next(iter(groups))
        if hit is None: groups.setdefault("unassigned:" + f["rel"], []).append(f["rel"])
        else: groups[hit].append(f["rel"])
    out = [{"files": v, "why": ("unassigned description: assign it to a group" if k.startswith("unassigned:") else "same base name" if len(v) > 1 else "separate")} for k, v in groups.items()]
    return out, note


def next_concept_id():
    root = croot(); root.mkdir(parents=True, exist_ok=True); n = 0
    for p in root.iterdir():
        m = re.fullmatch(r"CS-(\d{4})", p.name)
        if m: n = max(n, int(m.group(1)))
    return "CS-%04d" % (n + 1)


KNOWN_FIELDS = ("name", "category", "dimensions_m", "required_features", "materials", "materials_colors", "backstory", "gameplay_purpose", "rigging",
                "permitted_variations", "prohibited_changes", "library_tags", "candidate_variants", "max_triangles", "priority", "description", "notes")


def new_revision_dir(cid):
    cd = croot() / cid; cd.mkdir(parents=True, exist_ok=True)
    rev = len([p for p in cd.iterdir() if p.is_dir() and p.name.startswith("revision-")]) + 1
    d = cd / ("revision-%03d" % rev); d.mkdir(); return d, rev


def create_concept(batch, group, disposable):
    bdir = inbox() / safe_name(batch)
    cid = (group.get("id") or "").strip().upper() or next_concept_id()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9\-]{1,40}", cid): raise ValueError("concept ID may use A-Z, 0-9 and '-'")
    d, rev = new_revision_dir(cid)
    c = {"id": cid, "revision": rev, "status": "Draft", "reference_images": [], "original_images": [], "source": {"batch": batch, "files": group["files"], "imported": time.strftime("%Y-%m-%d %H:%M:%S")}}
    desc = []
    for rel in group["files"]:
        src = bdir / safe_rel(rel)
        if not src.exists(): continue
        k = kind_of(src.name); name = safe_name(src.name)
        if (d / name).exists(): name = "%s_%s" % (hashlib.sha1(rel.encode()).hexdigest()[:6], name)
        if k == "image":
            shutil.copy2(src, d / name)  # byte-identical copy of the original
            c["original_images"].append(name)
            if src.suffix.lower() == ".webp":
                conv = bdir / safe_rel(rel + ".png")
                if conv.exists(): shutil.copy2(conv, d / (name + ".png")); c["reference_images"].append(name + ".png")
            else:
                c["reference_images"].append(name)
            # a browser-converted PNG of a WEBP is attached automatically above
        elif k == "text":
            desc.append("<!-- from %s -->\n%s" % (rel, src.read_text(encoding="utf-8", errors="replace")))
        elif k == "json":
            try:
                j = json.loads(src.read_text(encoding="utf-8"))
                if isinstance(j, dict):
                    for key in KNOWN_FIELDS:
                        if key in j and key != "description": c[key] = j[key]
                    if j.get("description"): desc.append(str(j["description"]))
                    c["imported_json"] = {k2: v for k2, v in j.items() if k2 not in KNOWN_FIELDS and k2 not in ("id", "revision")}
            except Exception as e:
                c.setdefault("import_warnings", []).append("could not read %s: %r" % (rel, e))
    for f in group["files"]:
        if f.lower().endswith(".webp.png"): pass
    if group.get("name"): c["name"] = group["name"].strip()[:120]
    elif "name" not in c:
        imgs = [f for f in group["files"] if kind_of(f) == "image"]
        if imgs: c["name"] = pathlib.PurePosixPath(imgs[0]).stem[:120]; c["name_source"] = "file name (edit me)"
    if disposable: c["disposable_test"] = True
    (d / "concept.json").write_text(json.dumps(c, indent=1), encoding="utf-8")
    if desc: (d / "description.md").write_text("\n\n".join(desc), encoding="utf-8")
    return {"id": cid, "revision": rev, "rev_dir": str(d)}


def concept_view(rev_dir, with_tasks=None, rows=None):
    d = pathlib.Path(rev_dir)
    ok, reason, c = concepts.check_eligibility(d)
    if c is None: return {"rev_dir": str(d), "error": reason}
    raw = json.loads((d / "concept.json").read_text(encoding="utf-8"))
    ap = None
    try: ap = json.loads((d / "approval.json").read_text(encoding="utf-8"))
    except Exception: pass
    ext = None
    try: ext = json.loads((d / "extraction.json").read_text(encoding="utf-8"))
    except Exception: pass
    dec = concepts.owner_decision(d)
    if raw.get("disposable_test"): status = "Practice (disposable)"
    elif dec.get("decision") == "rejected": status = "Rejected"
    elif dec.get("decision") == "changes_requested": status = "Changes requested"
    elif ap and ok: status = "Approved for production"
    elif ap and not ok: status = "Approval outdated"
    else: status = "Awaiting owner approval"
    revs = sorted(p.name for p in d.parent.iterdir() if p.is_dir() and p.name.startswith("revision-"))
    return {"rev_dir": str(d), "id": c["id"], "revision": c["revision"], "concept": raw, "description": c["_description"], "images": c["_images"],
            "original_images": [str(d / x) for x in raw.get("original_images", []) if (d / x).exists()],
            "eligible": ok, "eligibility": reason, "status": status, "approval": ap, "decision": dec, "extraction": ext, "hash": c["_hash"],
            "revisions": revs, "latest": d.name == revs[-1], "proposed_method": propose_method(c),
            "candidate_variants": raw.get("candidate_variants") or cfg().get("candidate_variants", 3),
            "method_detail": method_detail(c), "lifecycle": lifecycle_view(d, raw, status, dec, c, rows), "rig": rig_status(c)}


RIG_BONES = {"humanoid": 65, "quadruped": 50, "none": 0}


def rig_estimate(c, spec):
    """ESTIMATE only (from the template and requested articulation); never reported as generated."""
    st = (spec.get("skeleton_type") or "auto")
    if st == "auto": st = {"humanoid": "humanoid", "quadruped": "quadruped"}.get(assetmgmt.classify(c.get("category") or "", c.get("name") or "", c.get("_description") or "")["class"], "none")
    if spec.get("enabled") is False or st == "none": return {"skeleton": "none", "bones": 0, "complexity": "none"}
    n = RIG_BONES.get(st, 40) + (30 if spec.get("fingers") else 0) + (6 if spec.get("eyes") else 0) + (4 if spec.get("eyelids") else 0) + (4 if spec.get("jaw") else 0) + (6 if spec.get("tongue") else 0) + (4 if spec.get("neck") else 0) + (12 if spec.get("tail") else 0) + 2 * len(spec.get("specialized_structures") or []) + len(spec.get("facial_blend_shapes") or [])
    pts = n // 20 + len(spec.get("animation_clips") or []) // 3 + (2 if spec.get("fingers") else 0) + (1 if spec.get("jaw") or spec.get("tongue") else 0)
    return {"skeleton": st, "bones": n, "complexity": "low" if pts < 4 else "medium" if pts < 8 else "high"}


def rig_status(c):
    """Requested (concept.json) / estimated / generated + validated (latest rig_report.json found for this concept). Nothing here is invented."""
    spec = c.get("rigging_spec") or {}; out = {"requested": spec, "estimated": rig_estimate(c, spec), "generated": None, "validated": None}
    try:
        cls = assetmgmt.classify(c.get("category") or "", c.get("name") or "", c.get("_description") or "")["class"]
        out["planned_modules"] = rigmodules.plan(dict(spec, **{"class": cls, "text": c.get("_description") or "", "specialized_structures": spec.get("specialized_structures") or c.get("rigging") or []}))
        out["planned_modules"].pop("bones", None)
    except Exception as e: out["planned_modules"] = {"error": repr(e)}
    best = None
    for base in list((ws() / "awaiting_review").glob(c["id"] + "_r*")) + [pathlib.Path(r["outdir"]) for r in (db().all() if (ws() / "tasks.db").exists() else []) if r.get("concept_id") == c["id"] and r.get("outdir")]:
        for rp in (base.rglob("rig_report.json") if base.exists() else []):
            if best is None or rp.stat().st_mtime > best.stat().st_mtime: best = rp
    if best:
        try:
            rr = json.loads(best.read_text(encoding="utf-8")); out["generated"] = {"bones": rr.get("bones") if isinstance(rr.get("bones"), int) else len(rr.get("bones") or []), "template": rr.get("template"), "report": str(best)}
            dfm = rr.get("deformation") or {}; clips = rr.get("clips") or {}
            out["validated"] = {"deformation": dfm if isinstance(dfm, (str, int, float)) else {k: dfm[k] for k in list(dfm)[:4]}, "clips": clips if isinstance(clips, (str, int, float)) else {k: clips[k] for k in list(clips)[:4]}, "warnings": (rr.get("warnings") or [])[:6]}
        except Exception: pass
    return out


def concept_job_plan(c):
    """Category -> workflow/rig for a job made from a concept. Unsupported classes are refused with the reason (never replaced silently)."""
    cls = assetmgmt.classify(c.get("category") or "", c.get("name") or "", c.get("_description") or "")
    if not cls["supported"]: raise ValueError("%s: %s" % (cls["label"], cls["method"]))
    spec = c.get("rigging_spec") or {}; k = cls["class"]
    wf, cat, rig = {"humanoid": ("character", "major_creature", "humanoid"), "quadruped": ("character", "major_creature", "quadruped"), "organic_creature": ("character", "major_creature", None),
                    "static_prop": ("prop", "medium_prop", None), "interactive_machinery": ("prop", "large_machinery", None),
                    "modular_architecture": ("environment", "modular_wall", None), "complete_room": ("environment", "modular_wall", None),
                    "functional_equipment": ("equipment", "equipment", None), "industrial_environment": ("station", "environment_station", None)}[k]
    st = spec.get("skeleton_type") or "auto"
    if spec.get("enabled") is False or st == "none": rig = None
    elif st in ("humanoid", "quadruped"): rig = st
    note = None
    if k == "organic_creature" and rig is None and spec.get("enabled") is not False and st == "auto": note = "organic creature: no organic/serpent rig template exists yet, so the mesh is produced without a rig (choose humanoid or quadruped skeleton to force one)"
    return {"workflow": wf, "category": cat, "rig_template": rig, "rigging_spec": spec, "class": k, "note": note}


def lifecycle_view(d, raw, status, dec, c, rows=None):
    """Lifecycle state for filters/badges. Explicit owner states (archived, integrated) win; otherwise it is derived from real records."""
    m = amgr(); cdir = d.parent; lc = m.lifecycle(cdir); st = lc["state"]
    if st not in ("archived", "integrated", "rejected"):
        try: rows = rows if rows is not None else db().all()
        except Exception: rows = []
        mine = [r for r in rows if r.get("concept_id") == c["id"]]
        states = [r["state"] for r in mine if r.get("rev_dir") == str(d)] or [r["state"] for r in mine]
        review = (ws() / "awaiting_review" / ("%s_r%03d" % (c["id"], c["revision"]))).exists()
        if dec.get("decision") == "rejected": st = "rejected"
        elif any(x in ("running", "validating", "repairing", "pending", "held") for x in states): st = "in_production"
        elif review: st = "awaiting_review"
        elif states and states[-1] in ("failed", "blocked"): st = "failed"
        elif status == "Approved for production": st = "approved"
        elif raw.get("name") and raw.get("category") and status != "Approval outdated": st = "awaiting_approval"
        else: st = "draft"
    cls = assetmgmt.classify(raw.get("category") or "", raw.get("name") or "", c.get("_description") or "")
    kind = assetmgmt.entity_kind(cls["class"], bool(raw.get("disposable_test")))
    try: created = time.mktime(time.strptime(str((raw.get("source") or {}).get("imported", ""))[:19], "%Y-%m-%d %H:%M:%S"))
    except Exception: created = d.stat().st_mtime
    return {"state": st, "label": assetmgmt.LIFECYCLE_LABELS.get(st, st), "favorite": lc["favorite"], "protected": lc["protected"], "kind": kind, "created": created,
            "recent": (time.time() - created) < 3 * 86400, "history": lc["history"][-5:]}


def method_detail(c):
    """Category FIRST, then method. Unsupported workflows are explained, never silently replaced by an unsuitable generator."""
    cls = assetmgmt.classify(c.get("category") or "", c.get("name") or "", c.get("_description") or c.get("description") or "")
    d = dict(cls, category_known=bool((c.get("category") or "").strip()), name_known=bool((c.get("name") or "").strip()))
    notes = []
    if not d["category_known"]: notes.append("No category is set: classified as '%s' from the %s. Check it, or set the category." % (cls["label"], cls["source"]))
    if not d["name_known"]: notes.append("The asset has no name yet.")
    if cls["class"] in ("organic_creature", "humanoid", "quadruped") and not c.get("_images") and not c.get("reference_images"): notes.append("No reference image: concept art is generated first (needs your approval).")
    dims = c.get("dimensions_m") or {}
    if cls["class"] in ("interactive_machinery", "static_prop") and all(dims.get(k) for k in "xyz") and (lib_root() / "registry.json").exists():
        try:
            r = hybrid.route(lib_root(), {"query_tags": c.get("library_tags") or [w for w in re.split(r"\W+", (c.get("name", "") + " " + (c.get("category") or "")).lower()) if len(w) > 2],
                                          "target_dims": [dims["x"], dims["y"], dims["z"]], "max_triangles": c.get("max_triangles", 50000)})
            if r["method"] == "A": notes.append("A licensed library asset ('%s') fits and can be modified instead." % r["asset"])
        except Exception: pass
    d["notes"] = notes; return d


def propose_method(c):
    d = method_detail(c)
    return ("%s - %s%s" % (d["label"], d["method"], (" Note: " + " ".join(d["notes"])) if d["notes"] else "")) if d["supported"] else ("UNSUPPORTED (%s): %s" % (d["label"], d["method"]))


def all_concepts():
    out = []
    try: rows = db().all()
    except Exception: rows = []
    for rd in concepts.discover(croot()):
        try: out.append(concept_view(rd, rows=rows))
        except Exception as e: out.append({"rev_dir": rd, "error": repr(e)})
    return out


def save_concept(rev_dir, fields):
    d = pathlib.Path(rev_dir); c = json.loads((d / "concept.json").read_text(encoding="utf-8"))
    errs = []
    new = dict(c)
    for k in ("name", "category", "backstory", "gameplay_purpose", "rigging", "notes"):
        if k in fields:
            v = str(fields[k] or "").strip()
            if v: new[k] = v[:4000]
            else: new.pop(k, None)
    for k in ("required_features", "materials", "permitted_variations", "prohibited_changes", "library_tags"):
        if k in fields:
            v = fields[k]
            if isinstance(v, str): v = [x.strip() for x in re.split(r"[\n;]+", v) if x.strip()]
            if v: new[k] = v[:50]
            else: new.pop(k, None)
    if "dimensions_m" in fields:
        dm = fields["dimensions_m"] or {}
        vals = {}
        for a in "xyz":
            x = dm.get(a)
            if x in (None, ""): continue
            try:
                x = float(x); assert 0.01 <= x <= 100; vals[a] = x
            except Exception: errs.append("dimension %s must be a number between 0.01 and 100 m" % a)
        if vals and len(vals) < 3: errs.append("give all three dimensions or none")
        if len(vals) == 3: new["dimensions_m"] = vals
        elif not vals: new.pop("dimensions_m", None)
    for k, lo, hi in (("candidate_variants", 1, 6), ("max_triangles", 500, 200000), ("priority", 1, 9)):
        if k in fields and fields[k] not in (None, ""):
            try:
                v = int(fields[k]); assert lo <= v <= hi; new[k] = v
            except Exception: errs.append("%s must be %s..%s" % (k, lo, hi))
    if "rigging_spec" in fields:
        rs = fields["rigging_spec"] or {}; spec = {}
        if rs.get("enabled") is not None: spec["enabled"] = bool(rs["enabled"])
        if rs.get("skeleton_type") in ("humanoid", "quadruped", "none", "auto", None, ""): spec["skeleton_type"] = rs.get("skeleton_type") or "auto"
        else: errs.append("skeleton type must be humanoid, quadruped, none or auto")
        for k in ("fingers", "eyes", "eyelids", "jaw", "tongue", "neck", "tail"): spec[k] = bool((rs.get("articulation") or {}).get(k))
        for k in ("body_regions", "specialized_structures", "facial_blend_shapes", "animation_clips"):
            v = rs.get(k, [])
            if isinstance(v, str): v = [x.strip() for x in re.split(r"[\n;,]+", v) if x.strip()]
            spec[k] = v[:40]
        new["rigging_spec"] = spec
    if "disposable" in fields:
        if fields["disposable"]: new["disposable_test"] = True
        else: new.pop("disposable_test", None)
    if errs: return False, errs, None
    desc = fields.get("description")
    approved = (d / "approval.json").exists()
    if approved:  # never edit an approved revision: create the next one; approval does not carry over
        nd, rev = new_revision_dir(c["id"])
        for p in d.iterdir():
            if p.is_file() and p.name not in ("approval.json", "owner_decision.json", "concept.json"): shutil.copy2(p, nd / p.name)
        new["revision"] = rev; new["status"] = "Draft"; new["derived_from_revision"] = c["revision"]
        d = nd
    (d / "concept.json").write_text(json.dumps(new, indent=1), encoding="utf-8")
    if desc is not None: (d / "description.md").write_text(str(desc), encoding="utf-8")
    return True, ("new revision created (approval does not carry over)" if approved else "saved"), str(d)


# ------------------------------------------------------------------ Ollama vision extraction (results shown for owner review; never auto-applied)
EXTRACT_SCHEMA = {"type": "object", "required": ["concept_name", "asset_category", "visible_text", "visual_characteristics", "required_features", "materials",
                                                 "dimensions_m", "conflicts", "unclear", "views_present", "multiple_distinct_assets"],
                  "properties": {"concept_name": {"type": ["string", "null"]}, "asset_category": {"type": ["string", "null"]},
                                 "visible_text": {"type": "string"}, "visual_characteristics": {"type": "array", "items": {"type": "string"}},
                                 "dimensions_m": {"type": ["object", "null"], "properties": {"x": {"type": ["number", "null"]}, "y": {"type": ["number", "null"]}, "z": {"type": ["number", "null"]}}},
                                 "dimension_notes": {"type": ["string", "null"]}, "required_features": {"type": "array", "items": {"type": "string"}},
                                 "materials": {"type": "array", "items": {"type": "string"}}, "colors": {"type": "array", "items": {"type": "string"}},
                                 "backstory": {"type": ["string", "null"]}, "gameplay_purpose": {"type": ["string", "null"]}, "rigging_requirements": {"type": ["string", "null"]},
                                 "permitted_variations": {"type": "array", "items": {"type": "string"}}, "prohibited_changes": {"type": "array", "items": {"type": "string"}},
                                 "triangle_budget": {"type": ["string", "null"]}, "views_present": {"type": "array", "items": {"type": "string"}},
                                 "multiple_distinct_assets": {"type": "boolean"}, "conflicts": {"type": "array", "items": {"type": "string"}},
                                 "unclear": {"type": "array", "items": {"type": "string"}},
                                 "animations_requested": {"type": "array", "items": {"type": "string"}}, "skeleton_type": {"type": ["string", "null"]}, "rigging_enabled": {"type": ["boolean", "null"]},
                                 "body_regions": {"type": "array", "items": {"type": "string"}}, "specialized_structures": {"type": "array", "items": {"type": "string"}},
                                 "facial_blend_shapes": {"type": "array", "items": {"type": "string"}},
                                 "articulation": {"type": ["object", "null"], "properties": {k: {"type": ["boolean", "null"]} for k in ("fingers", "eyes", "eyelids", "jaw", "tongue", "neck", "tail")}}}}


def ollama_json(model, prompt, schema, images, timeout=600):
    body = {"model": model, "messages": [{"role": "user", "content": prompt, "images": [base64.b64encode(open(p, "rb").read()).decode() for p in images]}],
            "stream": False, "think": False, "format": schema, "keep_alive": "10m", "options": {"num_ctx": 8192, "temperature": 0.1}}
    req = urllib.request.Request(cfg()["ollama_url"].rstrip("/") + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(json.loads(r.read())["message"]["content"])


def job(fn, *a):
    jid = secrets.token_hex(6); JOBS[jid] = {"status": "running", "started": time.time()}
    def run():
        try: JOBS[jid].update(status="done", result=fn(*a))
        except Exception as e: JOBS[jid].update(status="error", error="%r" % e, trace=traceback.format_exc()[-1500:])
        JOBS[jid]["seconds"] = round(time.time() - JOBS[jid]["started"], 1)
    threading.Thread(target=run, daemon=True).start(); return jid


def extract(rev_dir):
    """Universal requirements interpretation: text, TXT files, images, sketches or any combination. Images -> the vision model; text only -> the text (planner) model."""
    d = pathlib.Path(rev_dir); c = concepts.load_concept(d)
    text = (c["_description"] or "").strip(); imgs = c["_images"][:4]
    if not imgs and not text: raise ValueError("nothing to read yet: this concept has no written description and no image. Add a description (or a .txt file) or an image first.")
    ok, msg = ensure_private_ollama()
    if not ok: raise RuntimeError("private Ollama is not running: %s" % msg)
    model = cfg()["models"]["vision"] if imgs else cfg()["models"].get("planner") or cfg()["models"]["vision"]; t = time.time()
    common = ("Extract ONLY what is stated or shown; NEVER invent requirements. Use null or [] when something is not given. Copy readable written text verbatim into visible_text. "
              "Report dimensions in metres only if written (dimension_notes: where they came from; convert cm/mm/feet/inches). Axes: x = width (left-right), y = depth/length (front-back), z = HEIGHT (up); a stated height always goes in z, a stated length in y. List every contradiction under conflicts and do NOT resolve it; "
              "list ambiguities under unclear. multiple_distinct_assets: true ONLY if several DIFFERENT designs are described. "
              "concept_name is the name of the asset itself (e.g. 'THE BELLOWS'), NEVER the game title, studio logo or document header (not 'CONTAINMENT SHIFT', not 'ASSET PRODUCTION PACKAGE'). "
              "asset_category is what the asset is (e.g. 'Creature (Hostile)', 'Industrial machinery', 'Modular room'), taken from a Category/Type field when written. "
              "required_features, materials, colors, rigging_requirements, animations_requested (e.g. walk, run, attack, death), skeleton_type, rigging_enabled, body_regions, "
              "articulation (fingers, eyes, eyelids, jaw, tongue, neck, tail: true only if requested), specialized_structures and facial_blend_shapes are filled only from the text. "
              "triangle_budget only if given.\n\nWRITTEN DESCRIPTION:\n" + (text[:6000] or "(none: read the image(s) only)"))
    if imgs: prompt = "You are reading game concept artwork (possibly a concept sheet with written notes) for a 3D production pipeline, together with any written description. " + common + "\nList views_present (front, side, rear, three-quarter, detail)."
    else: prompt = "You are reading a TEXT-ONLY game asset description for a 3D production pipeline (no image is available). " + common + "\nviews_present must be []."
    res = ollama_json(model, prompt, EXTRACT_SCHEMA, imgs)
    for k in ("concept_name", "asset_category"):  # sheet headers are not asset names (seen on the laptop: 'CONTAINMENT SHIFT' / 'ASSET PRODUCTION PACKAGE')
        v = (res.get(k) or "").strip().lower()
        if v and (v in ("containment shift",) or "production package" in v or "asset package" in v):
            res.setdefault("unclear", []).append("%s looked like a sheet header (%r); please fill it in" % (k, res[k])); res[k] = None
    dm, dnotes, dconf = dimparse.validate(res.get("dimensions_m"), text)  # structured check: written dimensions beat the model's axis guesses
    if dm is not None or res.get("dimensions_m"): res["dimensions_m"] = dm
    res["dimension_validation"] = {"notes": dnotes, "corrections": dconf}
    if dconf: res.setdefault("conflicts", []).extend(["dimensions: " + x for x in dconf])
    cls = assetmgmt.classify(res.get("asset_category") or c.get("category") or "", res.get("concept_name") or c.get("name") or "", text)
    res["category_class"] = cls["class"]; res["category_class_label"] = cls["label"]; res["category_class_source"] = cls["source"]
    rec = {"model": model, "input": ("text + %d image(s)" % len(imgs)) if imgs and text else ("%d image(s)" % len(imgs)) if imgs else "text only", "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
           "seconds": round(time.time() - t, 1), "images": [pathlib.Path(p).name for p in imgs],
           "status": "UNVERIFIED model reading; the owner reviews and applies fields", "result": res}
    (d / "extraction.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec


def vision_grouping(batch):
    imgs = [f for f in list_batch(batch) if f["kind"] == "image" and not f["rel"].lower().endswith(".webp")][:8]
    if len(imgs) < 2: raise ValueError("need at least two images")
    ok, msg = ensure_private_ollama()
    if not ok: raise RuntimeError("private Ollama is not running: %s" % msg)
    sch = {"type": "object", "required": ["groups", "reasons"], "properties": {"groups": {"type": "array", "items": {"type": "array", "items": {"type": "integer"}}}, "reasons": {"type": "array", "items": {"type": "string"}}}}
    res = ollama_json(cfg()["models"]["vision"], "These %d images are numbered 0..%d in order. Group images that show the SAME single object/creature/room "
                      "(for example front, side and rear views of one design). Different designs go in different groups. Every index appears in exactly one group." % (len(imgs), len(imgs) - 1),
                      sch, [f["path"] for f in imgs])
    seen = set(); groups = []
    for g in res.get("groups", []):
        g2 = [i for i in g if isinstance(i, int) and 0 <= i < len(imgs) and i not in seen]; seen.update(g2)
        if g2: groups.append({"files": [imgs[i]["rel"] for i in g2], "why": "Ollama suggestion (check it)"})
    for i, f in enumerate(imgs):
        if i not in seen: groups.append({"files": [f["rel"]], "why": "not placed by Ollama"})
    return {"groups": groups, "reasons": res.get("reasons", [])}


# ------------------------------------------------------------------ gallery
def gallery():
    ar = ws() / "awaiting_review"; items = []
    if not ar.exists(): return items
    reviews = latest_supervisor_review()
    for d in sorted((p for p in ar.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True):
        try: rec = json.loads((d / "asset_record.json").read_text(encoding="utf-8"))
        except Exception: continue
        try: own = json.loads((d / "owner_review.json").read_text(encoding="utf-8"))
        except Exception: own = {}
        cands = rec.get("candidates") or [{"name": "candidate_1", "dir": ".", "valid": True, "previews": [p for p in rec.get("files", []) if p.endswith(".png")],
                                            "dims_m": (rec.get("validation") or {}).get("dims"), "tris": (rec.get("validation") or {}).get("tris"),
                                            "fbx": next((p for p in rec.get("files", []) if p.endswith(".fbx")), None), "blend": next((p for p in rec.get("files", []) if p.endswith(".blend")), None)}]
        views = []
        for cd in cands:
            base = (d / cd["dir"]) if not os.path.isabs(cd["dir"]) else pathlib.Path(cd["dir"])
            pv = {}
            for p in cd.get("previews") or []:
                for v in ("front", "side", "rear", "three_quarter", "top"):
                    if p.endswith("_%s.png" % v): pv[v] = str(base / p)
            lic = None
            if (base / "provenance.json").exists():
                try: lic = json.loads((base / "provenance.json").read_text())
                except Exception: pass
            views.append(dict(cd, base=str(base), renders=pv, license=lic or rec.get("provenance"), owner=own.get(cd["name"])))
        items.append({"item": d.name, "dir": str(d), "record": rec, "candidates": views, "practice": bool(rec.get("disposable")),
                      "reference_images": rec.get("reference_images") or [], "supervisor_review": reviews.get(d.name)})
    return items


def latest_supervisor_review():
    out = {}
    sd = ws() / "supervisor"
    if not sd.exists(): return out
    for p in sorted(sd.glob("*/review.md")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        for line in txt.splitlines():
            m = re.match(r"^#+\s*(\S+_r\d{3})\b", line)
            if m: out[m.group(1)] = {"package": p.parent.name, "text": txt[:6000]}
    return out


# ------------------------------------------------------------------ outputs: every file of every task (failed tasks included)
MESH_EXT = (".glb", ".fbx", ".blend")


def _attempt_entry(d):
    """One attempt / candidate folder: raw mesh, refined meshes, blend, previews, reports. Status from attempt.json when present."""
    try: a = json.loads((d / "attempt.json").read_text(encoding="utf-8"))
    except Exception: a = {}
    files = [p for p in d.rglob("*") if p.is_file()][:400]
    def pick(pred): return [str(p) for p in files if pred(p)]
    raw = pick(lambda p: p.suffix.lower() == ".glb" and (p.parent.name == "comfy" or p.name.startswith("raw_")))
    refined = pick(lambda p: p.suffix.lower() in (".glb", ".fbx") and p not in [pathlib.Path(x) for x in raw])
    return {"name": d.name, "dir": str(d), "status": a.get("status"), "score": a.get("score"), "reference": a.get("reference"), "seed": a.get("seed"),
            "failures": a.get("failures"), "warnings": a.get("warnings"), "repairs": a.get("repairs"), "judge": a.get("judge"),
            "raw_meshes": raw, "refined_meshes": refined, "blends": pick(lambda p: p.suffix.lower() == ".blend"),
            "previews": pick(lambda p: p.suffix.lower() == ".png" and any(v in p.name for v in ("_three_quarter", "_front", "_side", "_rear", "_top"))),
            "comfy_previews": pick(lambda p: p.suffix.lower() == ".png" and p.parent.name == "comfy"),
            "reports": pick(lambda p: p.suffix.lower() == ".json"), "animations": pick(lambda p: p.suffix.lower() in (".mp4", ".gif", ".webm"))}


def tier_of(cand, owner, sup):
    if owner and owner.get("decision") == "accept": return "owner_accepted"
    if owner and owner.get("decision") == "reject": return "owner_rejected"
    if sup: return "supervisor_reviewed" if cand.get("valid") else "failed"
    return "technically_validated" if cand.get("valid") else "failed"


def outputs_list():
    rows = db().all(); res = []
    for r in sorted(rows, key=lambda r: -r["id"]):
        od = pathlib.Path(r["outdir"]) if r.get("outdir") else None
        rv = ws() / "awaiting_review" / ("%s_r%03d" % (r["concept_id"], r["revision"]))
        n_meshes = 0
        for base in (od, rv):
            if base and base.exists(): n_meshes += sum(1 for p in base.rglob("*.glb"))
        res.append({"id": r["id"], "concept_id": r["concept_id"], "revision": r["revision"], "state": r["state"], "kind": r.get("kind") or "produce",
                    "error": (r.get("error") or "")[:300], "outdir": str(od) if od else None, "review_dir": str(rv) if rv.exists() else None, "meshes": n_meshes})
    return res


def outputs_task(tid):
    r = db().get(int(tid))
    if not r: raise ValueError("no such task")
    out = {"task": {k: r.get(k) for k in ("id", "concept_id", "revision", "state", "kind", "error", "attempts", "repair_attempts")}}
    try: c = concepts.load_concept(r["rev_dir"]); out["reference_images"] = c["_images"]; out["concept"] = {k: c.get(k) for k in ("name", "category", "dimensions_m", "required_features")}
    except Exception: out["reference_images"] = []
    od = pathlib.Path(r["outdir"]) if r.get("outdir") else None
    runs = []
    if od and od.exists():
        for run in sorted([p for p in od.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True):
            if run.name.startswith("run-"):
                prep = {}
                try: prep = json.loads((run / "refs" / "reference_prep.json").read_text(encoding="utf-8"))
                except Exception: pass
                runs.append({"name": run.name, "dir": str(run), "reference_crops": [str(run / "refs" / x["file"]) for x in prep.get("crops", [])],
                             "attempts": [_attempt_entry(a) for a in sorted(run.iterdir()) if a.is_dir() and a.name.startswith("attempt-")]})
            else:  # earlier builds wrote one folder per candidate/variant directly in the revision folder
                runs.append({"name": run.name + " (earlier build)", "dir": str(run), "reference_crops": [], "attempts": [_attempt_entry(run)]})
    out["runs"] = runs
    rv = ws() / "awaiting_review" / ("%s_r%03d" % (r["concept_id"], r["revision"]))
    review = None
    if (rv / "asset_record.json").exists():
        rec = json.loads((rv / "asset_record.json").read_text(encoding="utf-8"))
        try: own = json.loads((rv / "owner_review.json").read_text(encoding="utf-8"))
        except Exception: own = {}
        sup = latest_supervisor_review().get(rv.name)
        cands = []
        for cd in rec.get("candidates") or []:
            base = rv / cd["dir"] if not os.path.isabs(cd.get("dir", ".")) else pathlib.Path(cd["dir"])
            e = _attempt_entry(base); e.update(name=cd["name"], tier=tier_of(cd, own.get(cd["name"]), sup), score=cd.get("score"), failures=cd.get("failures"),
                                            warnings=cd.get("warnings"), dims_m=cd.get("dims_m"), tris=cd.get("tris"))
            e["repair_versions"] = [_attempt_entry(x) for x in sorted((base / "repairs").glob("repair-*"))] if (base / "repairs").exists() else []
            cands.append(e)
        review = {"item": rv.name, "dir": str(rv), "status": rec.get("status", "awaiting_review"), "candidates": cands,
                  "failed_attempts": rec.get("failed_attempts") or [], "profile": rec.get("profile"), "generation_attempts": rec.get("generation_attempts"),
                  "repair_attempts": rec.get("repair_attempts")}
    out["review"] = review
    hist = ws() / "awaiting_review" / "_history"
    out["previous_reviews"] = [str(p) for p in sorted(hist.glob(rv.name + "-*"))] if hist.exists() else []
    return out


def item_dir(item):
    d = (ws() / "awaiting_review" / safe_name(item)).resolve()
    if not (d / "asset_record.json").exists(): raise ValueError("unknown item")
    return d


def item_rev_dir(rec):
    return rec.get("rev_dir") or str(croot() / rec["concept_id"] / ("revision-%03d" % rec["revision"]))


def owner_review(item, cand, decision, note):
    d = item_dir(item); p = d / "owner_review.json"
    own = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if decision == "clear": own.pop(cand, None)
    else: own[cand] = {"decision": decision, "note": note, "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "by": "owner (Asset Studio)"}
    p.write_text(json.dumps(own, indent=1), encoding="utf-8")
    # task state follows the owner decision (files are never moved into Unity)
    rec = json.loads((d / "asset_record.json").read_text(encoding="utf-8")); dd = db()
    rows = [r for r in dd.all() if r["concept_id"] == rec["concept_id"] and r["revision"] == rec["revision"] and (r.get("kind") or "produce") == "produce" and r["state"] in ("awaiting_review", "completed", "rejected")]
    decs = [v["decision"] for v in own.values()]
    for r in rows:
        if "accept" in decs: dd.set(r["id"], "completed")
        elif decs and all(x == "reject" for x in decs): dd.set(r["id"], "rejected")
        else: dd.set(r["id"], "awaiting_review")
    return own


# ------------------------------------------------------------------ Claude supervisor
def claude_cli():
    cands = [shutil.which("claude")]
    if IS_WIN:
        h = pathlib.Path(os.environ.get("USERPROFILE", "~"))
        cands += [str(h / ".local" / "bin" / "claude.exe"), str(pathlib.Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd")]
    for c in cands:
        if c and pathlib.Path(c).exists(): return c
    return None


SUP = {"last_review": None, "last_result": None, "running": False}


def supervisor_info():
    c = cfg(); st = c.get("studio", {}); cli = claude_cli()
    pk = supervisor.list_packages(ws())
    latest = None
    for p in pk:
        if p["has_review"]:
            latest = {"package": p["name"], "text": (ws() / "supervisor" / p["name"] / "review.md").read_text(encoding="utf-8", errors="replace")[:8000]}; break
    interval = c["supervisor_interval_min"]
    last = SUP["last_review"] or (time.mktime(time.strptime(pk[0]["created"], "%Y-%m-%d %H:%M:%S")) if pk and pk[0].get("created") else None)
    return {"cli": cli, "available": bool(cli), "auto": bool(st.get("supervisor_auto")), "interval_min": interval, "packages": pk[:50],
            "awaiting": sum(1 for p in pk if p["status"] == "awaiting_supervisor_review"), "latest_review": latest, "running": SUP["running"],
            "last_result": SUP["last_result"], "next_review": (last + interval * 60) if last else None,
            "how": ("Claude Code CLI found: 'Review now' runs `claude -p` (read-only tools) on the newest package. Uses your normal Claude login and usage limits." if cli else
                    "Claude Code CLI not found on this computer. Packages are written every interval and wait for review (by a Claude session you start, or by you). The worker never waits for Claude.")}


def package_now(reason="manual"):
    return supervisor.write_package(ws(), db(), True, {"gpu": gpu_stats(), "free_ram_mb": ram_free_mb()}, reason)


def review_now():
    if SUP["running"]: return {"status": "already running"}
    pkg = pathlib.Path(package_now("review requested"))
    cli = claude_cli()
    if not cli:
        SUP["last_result"] = "package %s written; awaiting supervisor review (no Claude CLI on this computer)" % pkg.name
        return {"status": "awaiting_supervisor_review", "package": pkg.name}
    def run():
        SUP["running"] = True
        try:
            prompt = ("You are the hourly production supervisor for Containment Shift's local asset workforce. Read summary.md and package.json in this folder, then the "
                      "candidate folders listed there (renders, asset_record.json, validation.json, provenance). Review ONLY finished candidates, reference fidelity, "
                      "recurring failures, technical validation, resource issues and systemic modelling problems. Do not redo routine modelling. For each item write a "
                      "heading '## <dir name>' with specific deficiencies and recommended improvements. Do not approve anything; approvals belong to the owner. Output markdown only.")
            p = subprocess.run([cli, "-p", prompt, "--allowedTools", "Read,Glob,Grep", "--add-dir", str(ws() / "awaiting_review")], cwd=str(pkg),
                               capture_output=True, text=True, timeout=1800, creationflags=NOWIN)
            out = (p.stdout or "") + ("\n\nstderr: " + p.stderr[-1500:] if p.returncode else "")
            if p.returncode == 0 and out.strip():
                (pkg / "review.md").write_text(out, encoding="utf-8")
                m = json.loads((pkg / "package.json").read_text()); m["status"] = "reviewed"; m["reviewed_by"] = "Claude Code CLI"; (pkg / "package.json").write_text(json.dumps(m, indent=1))
                SUP["last_result"] = "reviewed %s" % pkg.name
            else:
                SUP["last_result"] = "Claude CLI did not complete (rc %s). Package left awaiting review. %s" % (p.returncode, out[-500:])
        except Exception as e:
            SUP["last_result"] = "Claude CLI error: %r (package left awaiting review)" % e
        finally:
            SUP["running"] = False; SUP["last_review"] = time.time()
    threading.Thread(target=run, daemon=True).start()
    return {"status": "started", "package": pkg.name}


CLEAN = {"last": 0}


def scheduled_cleanup():
    """Owner-enabled scheduled cleanup (retention.json scheduled_cleanup). Moves eligible items to recoverable trash; permanent deletion only if separately enabled."""
    m = amgr()
    if not m.retention().get("scheduled_cleanup") or time.time() - CLEAN["last"] < 6 * 3600: return
    CLEAN["last"] = time.time(); r = m.run_cleanup(); _write_clean_log(r)


def _write_clean_log(r):
    p = ws() / "logs" / "cleanup.log"; p.parent.mkdir(exist_ok=True)
    with open(p, "a", encoding="utf-8") as f: f.write("%s moved=%d skipped=%d purged=%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), len(r["moved_to_trash"]), len(r["skipped"]), r["purged"]))


def scheduler():
    while True:
        time.sleep(30)
        try: scheduled_cleanup()
        except Exception: pass
        try:
            c = cfg()
            if not c.get("studio", {}).get("supervisor_auto"): continue
            last = SUP["last_review"] or 0
            if time.time() - last >= c["supervisor_interval_min"] * 60 and worker_pid():
                SUP["last_review"] = time.time(); review_now()
        except Exception:
            pass


# ------------------------------------------------------------------ setup check
def setup_check():
    c = cfg(); res = []
    def add(name, ok, detail, fix=""): res.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400], "fix": fix})
    add("Python", sys.version_info >= (3, 10), sys.version.split()[0], "Install Python 3.10+ from python.org")
    oexe = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    add("Ollama installed", oexe.exists() or not IS_WIN, str(oexe), "Install Ollama from ollama.com")
    pv = ollama_up(c["ollama_url"])
    add("Workforce Ollama (private, localhost only)", pv, ("version %s at %s" % (pv, c["ollama_url"])) if pv else "not running (it starts automatically with Start or Extract)", "")
    models = []
    for url in (c["ollama_url"], "http://127.0.0.1:11434"):
        try:
            with urllib.request.urlopen(url + "/api/tags", timeout=3) as r: models = [m["name"] for m in json.loads(r.read())["models"]]; break
        except Exception: pass
    want = c["models"]["planner"]
    add("Configured model available", want in models, "%s (%s)" % (want, "found" if want in models else "models seen: %s" % ", ".join(models[:8]) or "Ollama not reachable"),
        "ollama pull %s" % want)
    be = pathlib.Path(c["blender_exe"])
    add("Blender installed", be.exists(), str(be), "Install Blender 5.x or fix blender_exe in Settings")
    for name, p in (("Production folder writable", ws()), ("Concepts folder writable", croot())):
        try:
            p.mkdir(parents=True, exist_ok=True); t = p / ".studio_write_test"; t.write_text("x"); t.unlink(); add(name, True, str(p))
        except Exception as e: add(name, False, "%s: %r" % (p, e), "Choose a writable folder")
    try: n = len(db().all()); add("Task database", True, "%s (%d tasks)" % (ws() / "tasks.db", n))
    except Exception as e: add("Task database", False, repr(e), "Close other tools using tasks.db")
    g = gpu_full(); add("GPU monitoring (nvidia-smi)", "error" not in g, json.dumps(g), "Install/repair the NVIDIA driver")
    add("RAM monitoring", ram_free_mb() is not None, "%s MB free" % ram_free_mb())
    add("Free asset library", (lib_root() / "registry.json").exists(), str(lib_root()), "Run '13 - Fetch free CC0 assets' (optional)")
    add("Standalone window (Microsoft Edge)", bool(edge_exe()) or not IS_WIN, edge_exe() or "not found; the default browser is used instead")
    add("Claude Code CLI (optional supervisor)", True, claude_cli() or "not installed: supervision uses review packages", "")
    (STATE / "setup_last.json").write_text(json.dumps({"ts": time.time(), "results": res}, indent=1))
    return res


def edge_exe():
    for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if pathlib.Path(p).exists(): return p
    return None


# ------------------------------------------------------------------ live view data
def live():
    w = worker_state(); st = w["status"]; out = {"worker": w}
    tid = st.get("task_id")
    if not tid: return out
    t = db().get(tid)
    if not t: return out
    out["task"] = {k: t[k] for k in ("id", "concept_id", "revision", "state", "repair_attempts", "kind", "error")}
    try:
        c = concepts.load_concept(t["rev_dir"]); out["concept_images"] = c["_images"]; out["concept_name"] = c.get("name")
    except Exception: pass
    od = pathlib.Path(t["outdir"]) if t.get("outdir") else None
    if od and od.exists():
        specs = sorted(od.glob("spec_attempt*.json"), key=lambda p: p.stat().st_mtime)
        if specs: out["spec"] = json.loads(specs[-1].read_text())
        dirs = sorted([p for p in od.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime)
        if dirs:
            ld = dirs[-1]; out["latest_dir"] = ld.name
            out["renders"] = [str(p) for p in sorted(ld.rglob("*.png"))][:8]
            for n in ("validation.json", "live_stages.json", "gen_report.json"):
                if (ld / n).exists():
                    try: out[n.split(".")[0]] = json.loads((ld / n).read_text())
                    except Exception: pass
        for n in ("reference_analysis.json", "method_decision.json"):
            if (od / n).exists():
                try: out[n.split(".")[0]] = json.loads((od / n).read_text())
                except Exception: pass
    out["history"] = db().history(tid, 30)
    return out


def log_tail(n=60):
    p = ws() / "logs" / "worker.log"
    if not p.exists(): return []
    with open(p, "rb") as f:
        f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 40000)); return f.read().decode("utf-8", "replace").splitlines()[-n:]


# ------------------------------------------------------------------ HTTP


def spawn_logged(args, logname):
    """Start a helper process that must outlive this request. PowerShell dies at once when it inherits this windowless server's invalid
    stdin/stdout handles, so give it real ones (stdin from NUL, stdout/stderr to a log file in reports/unity) and no console window."""
    logd = WF / "reports" / "unity"; logd.mkdir(parents=True, exist_ok=True)
    f = open(logd / logname, "w", encoding="utf-8")
    flags = (0x08000000 | 0x00000200) if os.name == "nt" else 0  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    p = subprocess.Popen(args, cwd=str(WF), creationflags=flags, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
    return p.pid


def provider_status(name):
    """What the installer wrote (status JSON + log tail). Nothing is inferred."""
    if name not in ("skintokens",): raise ValueError("unknown provider")
    rep = WF / "reports"; out = {"provider": name, "status": None, "log_tail": []}
    try: out["status"] = json.loads((rep / ("%s-status.json" % name)).read_text(encoding="utf-8-sig"))
    except Exception: pass
    try: out["log_tail"] = (rep / ("%s-install.txt" % name)).read_text(encoding="utf-8", errors="replace").splitlines()[-25:]
    except Exception: pass
    return out


def unity_status():
    """Real state only: reads what the Unity launchers wrote. Nothing here is guessed."""
    ws_ = pathlib.Path(os.path.expanduser("~")) / "Desktop" / "Containment Shift"; rep = WF / "reports" / "unity"; out = {"workspace": str(ws_), "workspace_exists": ws_.exists(), "builds": [], "playground": None, "status_files": {}}
    for f in sorted(rep.glob("*-status.json")) if rep.exists() else []:
        try:
            j = json.loads(f.read_text(encoding="utf-8-sig")); out["status_files"][f.stem] = {k: j.get(k) for k in ("result", "branch", "commit", "started", "finished", "steps", "build")}
            lt = str(j.get("log_tail") or ""); errs = [l.strip()[:300] for l in lt.replace("\\n", "\n").splitlines() if re.search(r"error CS\d+|Script Compilation Error|Build failed|BuildPlayerWindow", l)]
            if errs: out["status_files"][f.stem]["compile_errors"] = list(dict.fromkeys(errs))[:12]; out["status_files"][f.stem]["log"] = j.get("log")
        except Exception as e: out["status_files"][f.stem] = {"error": repr(e)}
    for d in sorted((ws_ / "Builds").glob("*"), reverse=True) if (ws_ / "Builds").exists() else []:
        bj = d / "build.json"; m = {}
        try: m = json.loads(bj.read_text(encoding="utf-8-sig"))
        except Exception: pass
        out["builds"].append({"dir": str(d), "exe": (d / "ContainmentShift.exe").exists(), "kind": m.get("kind"), "branch": m.get("branch"), "commit": m.get("commit"), "built": m.get("built"), "validation": m.get("validation")})
    out["experimental"] = {"branch": expbuild.BRANCH, "method": expbuild.METHOD, "builds": expbuild.list_builds(ws_ / "Builds", rep)}
    pb = ws_ / "Playground" / "build"
    if (pb / "AssetPlayground.exe").exists():
        try: out["playground"] = json.loads((pb / "build.json").read_text(encoding="utf-8-sig"))
        except Exception: out["playground"] = {"exe": True}
    lst = WF / "production" / "playground_assets.json"; out["staged_assets"] = json.loads(lst.read_text(encoding="utf-8")) if lst.exists() else []
    sh = rep / "playground-shots"; out["playground_shots"] = sorted(p.name for p in sh.glob("*.png")) if sh.exists() else []
    return out

def pipeline_jobs():
    """Read-only view of engine jobs: stage table, state, verdict."""
    out = []
    for p in sorted((pathlib.Path(cfg()["workspace"]) / "jobs").glob("job-*/job.json"), reverse=True)[:30]:
        try:
            j = json.loads(p.read_text(encoding="utf-8")); out.append({"job_id": j["job_id"], "state": j["state"], "created": j["created"], "category": j["interpretation"]["category"], "workflow": j["interpretation"]["workflow"],
                "stages": [{"name": s["name"], "status": s["status"], "attempts": s["attempts"], "seconds": s.get("seconds"), "error": s.get("error")} for s in j["stages"]], "verdict": j.get("verdict"), "log_tail": (j.get("log") or [])[-6:]})
        except Exception as e: out.append({"file": str(p), "error": repr(e)[:120]})
    return {"jobs": out}


def opt_reports():
    """Lists optimization_report*.json files found under the configured production/evidence roots (read-only; paths never taken from the client)."""
    out = []
    for root in [WF / "reports", WF / "production", WF / "evidence"]:
        if root.exists():
            for p in sorted(root.rglob("optimization_report*.json"))[:50]:
                try: out.append({"file": str(p.relative_to(WF)), "report": json.load(open(p))})
                except Exception as e: out.append({"file": str(p.relative_to(WF)), "error": repr(e)[:120]})
    return {"reports": out}

BULK_POLICY = {"delete_rejected": ["rejected_concepts"], "delete_practice": ["practice_assets"], "remove_failed": ["failed_outputs"], "remove_outdated_revisions": ["superseded_revisions"],
               "remove_unselected_candidates": ["unselected_candidates"]}


def storage_view():
    m = amgr(); out = m.storage(); out["categories_labels"] = {"source_meshes": "Source meshes", "optimized_assets": "Optimized assets", "textures": "Textures", "animations": "Animations", "candidates": "Candidates",
                                                              "temporary": "Temporary files", "archived": "Archived assets", "trash": "Trash", "ai_models": "AI models", "unity_builds": "Unity builds", "other_workforce": "Other workforce files"}
    rows = []  # per-concept sizes for sorting by size / age / category / status
    try: dbr = db().all()
    except Exception: dbr = []
    for rd in concepts.discover(croot()):
        try:
            v = concept_view(rd, rows=dbr); cd = pathlib.Path(rd).parent; size = assetmgmt.du(cd)[0]
            for r in dbr:
                if r.get("concept_id") == v["id"] and r.get("outdir") and pathlib.Path(r["outdir"]).exists(): size += assetmgmt.du(r["outdir"])[0]
            rv = ws() / "awaiting_review"
            for it in (rv.glob(v["id"] + "_r*") if rv.exists() else []): size += assetmgmt.du(it)[0]
            rows.append({"id": v["id"], "name": v["concept"].get("name"), "category": v["concept"].get("category") or v["method_detail"]["label"], "kind": v["lifecycle"]["kind"], "state": v["lifecycle"]["label"],
                         "bytes": size, "age_days": round(assetmgmt.age_days(v["lifecycle"]["created"]), 1), "favorite": v["lifecycle"]["favorite"], "protected": v["lifecycle"]["protected"]})
        except Exception: pass
    out["assets"] = rows; return out


def concept_targets(rev_dir):
    """A concept folder plus the outputs derived from it (review item, production output folders). Used for previews and trash moves."""
    d = pathlib.Path(rev_dir); cd = d.parent if d.name.startswith("revision-") else d; cid = cd.name
    t = [{"path": str(cd), "concept_id": cid, "concept_dir": str(cd), "label": "Concept %s (all revisions, approvals, decisions)" % cid, "kind": "concept"}]
    rv = ws() / "awaiting_review"
    for it in (sorted(rv.glob(cid + "_r*")) if rv.exists() else []): t.append({"path": str(it), "concept_id": cid, "label": "Finished-model review item %s" % it.name, "kind": "review item"})
    seen = set()
    try:
        for r in db().all():
            od = r.get("outdir")
            if r.get("concept_id") == cid and od and od not in seen and pathlib.Path(od).exists() and not str(od).startswith(str(cd)):
                seen.add(od); t.append({"path": od, "concept_id": cid, "label": "Production output folder (task #%s)" % r["id"], "kind": "production output"})
    except Exception: pass
    return t


def asset_action(b):
    """Lifecycle and deletion actions. Destructive ones return a PREVIEW (files, records, bytes, blockers) unless confirm is true."""
    m = amgr(); act = b["action"]; items = b.get("items") or []; confirm = b.get("confirm") is True
    flag = {"favorite": ("favorite", True), "unfavorite": ("favorite", False), "protect": ("protected", True), "unprotect": ("protected", False)}
    if act in flag:
        for rd in items: m.set_lifecycle(pathlib.Path(rd).parent if pathlib.Path(rd).name.startswith("revision-") else rd, **{flag[act][0]: flag[act][1]})
        return {"ok": True, "done": len(items)}
    if act in ("archive", "restore_archive", "reject", "unreject"):
        for rd in items:
            d = pathlib.Path(rd); cd = d.parent if d.name.startswith("revision-") else d
            if act == "archive":
                if m.lifecycle(cd)["protected"]: raise ValueError("%s is protected; unprotect it first" % cd.name)
                m.archive(cd)
            elif act == "restore_archive": m.set_lifecycle(cd, state=None)
            elif act == "reject":
                (d / "owner_decision.json").write_text(json.dumps({"decision": "rejected", "note": b.get("note", ""), "ts": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1)); (d / "approval.json").unlink(missing_ok=True); m.set_lifecycle(cd, state="rejected")
            else: (d / "owner_decision.json").unlink(missing_ok=True); m.set_lifecycle(cd, state=None)
        return {"ok": True, "done": len(items)}
    # destructive: build the target list
    targets = []
    if act in ("trash", "delete"):
        for rd in items: targets += concept_targets(rd)
    elif act in BULK_POLICY:
        for c in m.candidates(ignore_age=True, only=BULK_POLICY[act]): targets.append({"path": c["path"], "concept_id": c.get("concept_id"), "concept_dir": c.get("concept_dir"), "kind": c.get("kind"), "label": "%s %s" % (c.get("kind"), c.get("concept_id") or pathlib.Path(c["path"]).name)})
    elif act == "delete_all_practice_and_rejected":
        for c in m.candidates(ignore_age=True, only=["practice_assets", "rejected_concepts"]): targets.append({"path": c["path"], "concept_id": c.get("concept_id"), "concept_dir": c.get("concept_dir"), "kind": c.get("kind")})
    else: raise ValueError("unknown action %r" % act)
    seen = set(); targets = [t for t in targets if not (t["path"] in seen or seen.add(t["path"]))]
    pl = m.plan(targets)
    for row in pl["items"]: row["recoverable"] = True
    pl["note"] = "Moves to recoverable Trash (restore any time). Permanent deletion only happens when you empty the Trash. A lightweight knowledge record (settings, timings, metrics, failures, feedback) is kept."
    if not confirm: pl["preview"] = True; return pl
    res = m.move_to_trash(targets, "manual: %s" % act); return {"preview": False, "results": res, "moved": sum(1 for r in res if r["done"]), "blocked": sum(1 for r in res if not r["done"]), "freed_to_trash_bytes": sum(r.get("bytes", 0) for r in res if r["done"])}


class H(BaseHTTPRequestHandler):
    server_version = "AssetStudio/1"

    def log_message(self, fmt, *a):
        pass

    def _host_ok(self):
        return self.headers.get("Host", "") in ("127.0.0.1:%d" % PORT, "localhost:%d" % PORT)

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)): body = json.dumps(body, default=str).encode()
        elif isinstance(body, str): body = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff"); self.end_headers(); self.wfile.write(body)

    def _auth(self):
        if not self._host_ok(): self._send(403, {"error": "bad host"}); return False
        o = self.headers.get("Origin")
        if o and o not in ("http://127.0.0.1:%d" % PORT, "http://localhost:%d" % PORT): self._send(403, {"error": "bad origin"}); return False
        if self.headers.get("X-Studio-Token") != TOKEN and urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("t", [""])[0] != TOKEN:
            self._send(401, {"error": "token"}); return False
        LAST_REQ[0] = time.time(); return True

    def _body(self, limit=600_000_000):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit: raise ValueError("upload too large")
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if u.path in ("/", "/index.html"):
            if not self._host_ok(): return self._send(403, "bad host", "text/plain")
            html = (STUDIO / "ui" / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
            return self._send(200, html, "text/html; charset=utf-8")
        if u.path == "/api/ping":
            return self._send(200, {"app": "asset-studio", "pid": os.getpid()}) if self._host_ok() else self._send(403, {})
        if not self._auth(): return
        try:
            if u.path == "/file":
                p = resolve_allowed(q.get("p", ""))
                if not p or not p.is_file(): return self._send(404, {"error": "not found"})
                ct = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".json": "application/json", ".md": "text/plain; charset=utf-8",
                      ".txt": "text/plain; charset=utf-8", ".log": "text/plain; charset=utf-8", ".glb": "model/gltf-binary"}.get(p.suffix.lower(), "application/octet-stream")
                return self._send(200, p.read_bytes(), ct)
            routes = {"/api/state": lambda: {"worker": worker_state(), "counts": db().counts(), "config": cfg()},
                      "/api/tasks": lambda: tasks_view(), "/api/concepts": all_concepts, "/api/monitor": monitor, "/api/progress": progress_view, "/api/optimization_reports": opt_reports, "/api/pipeline_jobs": pipeline_jobs, "/api/unity": unity_status, "/api/providers/status": lambda: provider_status(q.get("provider", "skintokens")), "/api/shotwait": lambda: (time.sleep(min(float(q.get("s", 8)), 15)), {"ok": True})[1], "/api/live": live,
                      "/api/log": lambda: log_tail(int(q.get("n", 60))), "/api/gallery": gallery, "/api/supervisor": supervisor_info, "/api/setup": setup_check,
                      "/api/settings": lambda: {"config": cfg(), "bounds": BOUNDS, "limit_bounds": LIMIT_BOUNDS, "models": model_list()},
                      "/api/inbox": lambda: inbox_view(q.get("batch")), "/api/concept": lambda: concept_view(q["rev_dir"]),
                      "/api/job": lambda: JOBS.get(q.get("id"), {"status": "unknown"}),
                      "/api/storage": lambda: storage_view(), "/api/retention": lambda: amgr().retention(), "/api/cleanup/preview": lambda: amgr().cleanup_preview(), "/api/trash": lambda: amgr().list_trash(), "/api/knowledge": lambda: amgr().knowledge_list(), "/api/outputs": outputs_list, "/api/outputs/task": lambda: outputs_task(q["id"])}
            if u.path in routes: return self._send(200, routes[u.path]())
            self._send(404, {"error": "no route"})
        except Exception as e:
            self._send(500, {"error": repr(e), "trace": traceback.format_exc()[-1200:]})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path); q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if not self._auth(): return
        try:
            if u.path == "/api/upload":
                return self._send(200, upload(q.get("batch") or time.strftime("batch-%Y%m%d-%H%M%S"), q.get("path") or "file", self._body()))
            if u.path == "/api/concepts/crop":
                return self._send(200, crop(q["rev_dir"], q.get("mode", "add"), self._body()))
            b = json.loads(self._body(5_000_000) or b"{}")
            r = post_routes(u.path, b)
            if r is None: return self._send(404, {"error": "no route"})
            self._send(200, r)
        except ValueError as e:
            self._send(400, {"error": str(e)})
        except Exception as e:
            self._send(500, {"error": repr(e), "trace": traceback.format_exc()[-1200:]})


def model_list():
    for url in (cfg()["ollama_url"], "http://127.0.0.1:11434"):
        try:
            with urllib.request.urlopen(url + "/api/tags", timeout=3) as r: return sorted(m["name"] for m in json.loads(r.read())["models"])
        except Exception: pass
    return [cfg()["models"]["planner"]]


def tasks_view():
    rows = db().all(); st = read_status(); wp = worker_pid()
    for r in rows:
        r["stage"] = st.get("stage") if (wp and st.get("task_id") == r["id"]) else None
    rows.sort(key=lambda r: ({"running": 0, "validating": 0, "repairing": 0, "pending": 1, "held": 2}.get(r["state"], 3), r["priority"], r["id"]))
    return rows


def inbox_view(batch=None):
    d = inbox()
    if batch: return {"batch": batch, "files": list_batch(batch)}
    return {"batches": [p.name for p in sorted(d.iterdir()) if p.is_dir() and not p.name.startswith("_")]}


def upload(batch, rel, data):
    batch = safe_name(batch); dest = inbox() / batch / safe_rel(rel); dest.parent.mkdir(parents=True, exist_ok=True)
    k = kind_of(dest.name)
    if k == "other": raise ValueError("unsupported file type: %s (PNG, JPEG, WEBP, TXT, MD, JSON, ZIP)" % dest.name)
    if k == "image" and not (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")):
        raise ValueError("%s is not a valid PNG/JPEG/WEBP image" % dest.name)
    dest.write_bytes(data)
    saved = [dest]
    if k == "zip":
        od = inbox() / batch / "_originals"; od.mkdir(exist_ok=True); zp = od / dest.name; shutil.move(dest, zp)
        saved = extract_zip(zp, inbox() / batch / safe_name(dest.stem))
    return {"batch": batch, "saved": [p.relative_to(inbox() / batch).as_posix() for p in saved]}


def crop(rev_dir, mode, data):
    d = pathlib.Path(rev_dir)
    if not (d / "concept.json").exists() or not resolve_allowed(d): raise ValueError("unknown concept")
    if data[:8] != b"\x89PNG\r\n\x1a\n": raise ValueError("crop must be PNG")
    c = json.loads((d / "concept.json").read_text(encoding="utf-8"))
    if mode == "new":
        bt = "crop-" + time.strftime("%Y%m%d-%H%M%S"); upload(bt, "region.png", data)
        r = create_concept(bt, {"files": ["region.png"], "name": "%s region" % c.get("name", c["id"])}, False)
        nd = pathlib.Path(r["rev_dir"]); nc = json.loads((nd / "concept.json").read_text()); nc["split_from"] = {"concept": c["id"], "revision": c["revision"]}
        (nd / "concept.json").write_text(json.dumps(nc, indent=1)); return r
    if (d / "approval.json").exists():
        ok, msg, nd = save_concept(d, {}); d = pathlib.Path(nd); c = json.loads((d / "concept.json").read_text(encoding="utf-8"))
    n = 1
    while (d / ("clean_ref_%02d.png" % n)).exists(): n += 1
    name = "clean_ref_%02d.png" % n; (d / name).write_bytes(data)
    c.setdefault("reference_images", []).append(name); c.setdefault("clean_crops", []).append(name)
    (d / "concept.json").write_text(json.dumps(c, indent=1), encoding="utf-8")
    return {"rev_dir": str(d), "added": name}


def post_routes(path, b):
    if path == "/api/jobs/submit_brief":
        # Same engine as the CLI (app/pipeline.py). Optional reference images are files already uploaded to an inbox batch.
        import pipeline
        okd, why = amgr().can_start_production()
        if not okd: raise ValueError(why)
        brief = (b.get("brief") or "").strip()
        if len(brief) < 10: raise ValueError("write a short description of the asset (at least 10 characters)")
        imgs = []
        if b.get("batch"):
            for f in (b.get("files") or []): imgs.append(str(inbox() / safe_name(b["batch"]) / safe_name(f)))
        ov = dict(b.get("overrides") or {}); co = (b.get("category_override") or "auto")
        if co != "auto":   # editable category override; the interpreter's choice is the default
            m = {"equipment": ("equipment", "equipment", None), "station": ("station", "environment_station", None), "prop": ("prop", "medium_prop", None), "environment": ("environment", "modular_wall", None),
                 "character": ("character", "major_creature", "humanoid")}
            if co not in m: raise ValueError("unknown category override %r" % co)
            if co in ("equipment", "station") and not pipeline.interpret_brief(brief, imgs).get("equipment"): raise ValueError("no supported equipment/environment type recognised in the description (flashlight, wrench, valve, gauge, pump, pipe family, pumping station); name one or choose another category")
            if co in ("equipment", "station"):
                import equipment_stage; ov["equipment"] = equipment_stage.interpret({"name": brief[:300], "category": "", "_description": brief})
                if co == "station" and ov["equipment"]["family"] != "environment_station": ov["equipment"]["family"] = "environment_station"; ov["equipment"]["params"] = {}
            ov.update(workflow=m[co][0], category=m[co][1], rig_template=m[co][2])
        d = pipeline.submit(cfg()["workspace"], brief, imgs, overrides=ov, profile=b.get("profile") or "automatic")
        flags = 0x00000008 if os.name == "nt" else 0
        subprocess.Popen([sys.executable, str(WF / "app" / "pipeline.py"), "run", str(d)], cwd=str(WF), creationflags=flags, stdout=open(d / "engine.log", "w"), stderr=subprocess.STDOUT)
        j = json.loads((d / "job.json").read_text(encoding="utf-8")); return {"job_id": j["job_id"], "interpretation": j["interpretation"], "stages": [x["name"] for x in j["stages"]], "dir": str(d)}
    if path == "/api/jobs/reprocess_source":
        # Re-run refine -> gate on an EXISTING generated mesh inside the production workspace (no concept/3D regeneration). decimator=fallback forces
        # Blender COLLAPSE (CS_DISABLE_VENDOR=1) so the fallback path and its decimation_stalled blocker can be exercised on demand.
        import pipeline
        okd, why = amgr().can_start_production()
        if not okd: raise ValueError(why)
        ws = pathlib.Path(cfg()["workspace"]).resolve(); src = pathlib.Path(b.get("source_glb") or "").resolve()
        if ws not in src.parents: raise ValueError("source_glb must be inside the production workspace %s" % ws)
        brief = (b.get("brief") or "Reprocess of %s" % src.name).strip()
        ov = {"asset_id": safe_name(b.get("asset_id") or src.stem), "category": b.get("category") or "medium_prop", "workflow": b.get("workflow") or "prop", "rig_template": b.get("rig_template")}
        if b.get("height_m"): ov["height_m"] = float(b["height_m"])
        d = pipeline.submit_reprocess(cfg()["workspace"], src, brief, overrides=ov, profile=b.get("profile") or "automatic")
        env = dict(os.environ); fb = b.get("decimator") == "fallback"
        if fb: env["CS_DISABLE_VENDOR"] = "1"
        subprocess.Popen([sys.executable, str(WF / "app" / "pipeline.py"), "run", str(d)], cwd=str(WF), env=env, creationflags=(0x00000008 if os.name == "nt" else 0), stdout=open(d / "engine.log", "w"), stderr=subprocess.STDOUT)
        j = json.loads((d / "job.json").read_text(encoding="utf-8")); return {"job_id": j["job_id"], "dir": str(d), "reprocess_of": j["reprocess_of"], "forced_fallback_decimator": fb, "stages": [[x["name"], x["status"]] for x in j["stages"]]}
    if path == "/api/unity/send_to_playground":
        import unity_bridge
        p_ = pathlib.Path(b["path"]); kind = b.get("kind", "candidate")
        if not p_.exists(): raise ValueError("path does not exist: %s" % p_)
        L = unity_bridge.add(kind, p_, safe_name(b.get("id") or p_.name), b.get("status", "experimental"), b.get("name")); return {"staged_assets": L}
    if path == "/api/unity/build_playground":
        cmd = "& '%s' -Name playground -Playground -Kind playground -Inner; & '%s' -Inner" % (WF / "Unity-Build.ps1", WF / "Run-PlaygroundShots.ps1")
        pid = spawn_logged(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-Command", cmd], "studio-spawn-playground.log")
        return {"started": True, "pid": pid, "note": "Unity imports the staged assets, rebuilds the playground player (the previous build is kept if this fails), then runs the unattended screenshot check. About 3 minutes; status in /api/unity and reports/unity/playground-status.json."}
    if path == "/api/providers/install":  # fixed allow-list of install scripts; nothing here executes caller-supplied code
        prov = {"skintokens": "Install-SkinTokens.ps1"}
        if b.get("provider") not in prov: raise ValueError("unknown provider (allowed: %s)" % ", ".join(prov))
        if b.get("confirm") is not True: raise ValueError("confirm the install (large download, isolated environment, MIT-licensed)")
        script = prov[b["provider"]]
        if b.get("action") == "benchmark": script = {"skintokens": "Run-SkinTokensBench.ps1"}[b["provider"]]
        elif b.get("action") not in (None, "install"): raise ValueError("action must be install or benchmark")
        pid = spawn_logged(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(WF / script)], "studio-spawn-provider-%s.log" % b["provider"])
        return {"started": True, "pid": pid, "log": "reports/%s-install.txt" % b["provider"], "status": "/api/providers/status?provider=%s" % b["provider"]}
    if path == "/api/studio/restart":
        pid = spawn_logged(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(WF / "Restart-Studio.ps1")], "studio-spawn-restart.log")
        return {"started": True, "pid": pid, "note": "Studio restarts in a few seconds (production worker, Blender, ComfyUI and Ollama are not touched). Reload this page."}
    if path == "/api/unity/benchmark":
        pid = spawn_logged(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(WF / "Run-PlaygroundBench.ps1"), "-Inner"], "studio-spawn-bench.log")
        return {"started": True, "pid": pid, "note": "Benchmark running (about 10 minutes, a playground window is visible). Results: reports/unity/bench/<stamp>/bench.csv and bench.json; status in /api/unity."}
    if path == "/api/unity/build_game":
        pid = spawn_logged(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(WF / "Unity-Build.ps1"), "-Name", b.get("name", "baseline"), "-Branch", b.get("branch", "fix/annex-session-controls"), "-Inner"], "studio-spawn-game.log")
        return {"started": True, "pid": pid}
    if path == "/api/unity/build_experimental":  # explicit opt-in; never the default; read-only fetch of Astra's branch into Studio's own isolated clone
        if b.get("confirm") is not True: raise ValueError("confirm the experimental build (branch %s, not the stable game)" % expbuild.BRANCH)
        if worker_state()["state"] == "running" and b.get("while_worker_running") is not True:
            raise ValueError("the production worker is running; the experimental build would compete with it for the GPU/CPU. Pause the worker or wait (production keeps priority).")
        name = expbuild.new_name(); pid = spawn_logged(expbuild.build_args(WF / "Unity-Build.ps1", name), "studio-spawn-experimental.log")
        return {"started": True, "pid": pid, "name": name, "branch": expbuild.BRANCH, "note": "Experimental build of %s started (about 3+ minutes). It does not change the stable game; status in /api/unity." % expbuild.BRANCH}
    if path == "/api/unity/play_experimental":  # full-SHA check before launch
        ws_ = pathlib.Path(os.path.expanduser("~")) / "Desktop" / "Containment Shift"
        exe, sha = expbuild.check_launch(ws_ / "Builds", WF / "reports" / "unity", b.get("dir", ""), b.get("sha"))
        if os.name == "nt": subprocess.Popen([str(exe)], cwd=str(exe.parent))
        return {"launched": str(exe), "commit": sha, "kind": "experimental", "branch": expbuild.BRANCH}
    if path in ("/api/unity/play", "/api/unity/open_playground", "/api/unity/open_project"):
        ws_ = pathlib.Path(os.path.expanduser("~")) / "Desktop" / "Containment Shift"; tools_ = ws_ / "_tools"
        tgt = {"/api/unity/play": tools_ / "Play-Latest.cmd", "/api/unity/open_playground": ws_ / "Playground" / "build" / "AssetPlayground.exe", "/api/unity/open_project": tools_ / "Open-Unity-Project.cmd"}[path]
        if not tgt.exists(): raise ValueError("not available yet: %s (build it first)" % tgt.name)
        os.startfile(str(tgt)) if os.name == "nt" else None; return {"launched": str(tgt)}
    if path == "/api/inbox/suggest":
        g, note = suggest_groups(b["batch"], b.get("mode", "auto")); return {"groups": g, "note": note}
    if path == "/api/inbox/vision_group": return {"job": job(vision_grouping, b["batch"])}
    if path == "/api/retention":
        return amgr().save_retention(b) if b else amgr().retention()
    if path == "/api/cleanup/run":
        if b.get("confirm") is not True: raise ValueError("cleanup needs confirmation (preview first)")
        r = amgr().run_cleanup(); _write_clean_log(r); return r
    if path == "/api/trash/restore":
        m = amgr(); ids = [b["id"]] if b.get("id") else [t["id"] for t in m.list_trash() if t.get("concept_id") == b.get("concept_id")]
        if not ids: raise ValueError("nothing to restore")
        return {"restored": [m.restore(i) for i in ids]}
    if path == "/api/trash/empty":
        if b.get("confirm") != "EMPTY TRASH": raise ValueError('type EMPTY TRASH to permanently delete the trash contents (this cannot be undone)')
        return amgr().empty_trash(ids=b.get("ids"))
    if path == "/api/knowledge/remove":
        return {"removed": amgr().remove_knowledge(b["concept_id"])}
    if path == "/api/assets/action": return asset_action(b)
    if path == "/api/jobs/from_concept":
        import pipeline
        okd, why = amgr().can_start_production()
        if not okd: raise ValueError(why)
        d0 = pathlib.Path(b["rev_dir"]); c0 = concepts.load_concept(d0); concept_job_plan(c0)  # unsupported types are explained first
        ok, reason, c = concepts.check_eligibility(d0)
        if not ok: raise ValueError("not eligible for production: %s. (Tip: 'Read the requirements' then 'Fill empty fields' sets the missing name/category.)" % reason)
        plan = concept_job_plan(c)
        brief = ("%s. %s" % (c.get("name") or c["id"], c["_description"])).strip()[:6000]
        if len(brief) < 10: raise ValueError("the concept has no description to build from")
        ov = {"workflow": plan["workflow"], "category": plan["category"], "rig_template": plan["rig_template"], "rigging_spec": plan["rigging_spec"], "asset_id": c["id"]}
        if (c.get("dimensions_m") or {}).get("z"): ov["height_m"] = float(c["dimensions_m"]["z"])
        d = pipeline.submit(cfg()["workspace"], brief, c["_images"][:4], overrides=ov, profile="automatic")
        subprocess.Popen([sys.executable, str(WF / "app" / "pipeline.py"), "run", str(d)], cwd=str(WF), creationflags=(0x00000008 if os.name == "nt" else 0), stdout=open(d / "engine.log", "w"), stderr=subprocess.STDOUT)
        j = json.loads((d / "job.json").read_text(encoding="utf-8"))
        return {"job_id": j["job_id"], "plan": plan, "stages": [x["name"] for x in j["stages"]], "detail": "%s job started (%s)" % (assetmgmt.classify(c.get("category") or "", c.get("name") or "", c["_description"])["label"], plan["note"] or "workflow selected from the category")}
    if path == "/api/concepts/create":
        out = [create_concept(b["batch"], g, bool(g.get("disposable", b.get("disposable")))) for g in b["groups"] if g.get("files")]
        src = inbox() / safe_name(b["batch"]); done = inbox() / "_imported"; done.mkdir(exist_ok=True)
        if src.exists() and b.get("archive", True): shutil.move(str(src), str(done / ("%s-%s" % (src.name, int(time.time())))))
        return {"created": out}
    if path == "/api/concepts/extract": return {"job": job(extract, b["rev_dir"])}
    if path == "/api/concepts/save":
        ok, msg, nd = save_concept(b["rev_dir"], b.get("fields", {})); return {"ok": ok, "message": msg, "rev_dir": nd}
    if path == "/api/concepts/approve":
        items = b.get("items") or []; out = []
        if len(items) > 1 and b.get("confirm") != "APPROVE %d" % len(items): raise ValueError("type APPROVE %d to approve %d concepts" % (len(items), len(items)))
        for it in items:
            d = pathlib.Path(it["rev_dir"]); c = concepts.load_concept(d)
            typed = it.get("typed") if len(items) == 1 else c["id"]
            a = concepts.write_approval(d, typed or "", via="Asset Studio (owner typed %s)" % ("the concept ID" if len(items) == 1 else "the batch phrase"))
            (d / "owner_decision.json").unlink(missing_ok=True); out.append({"id": c["id"], "revision": c["revision"], "hash": a["content_hash"]})
        return {"approved": out}
    if path == "/api/concepts/decision":
        d = pathlib.Path(b["rev_dir"]); dec = b["decision"]
        if dec not in ("changes_requested", "rejected", "undecided"): raise ValueError("bad decision")
        if dec == "undecided": (d / "owner_decision.json").unlink(missing_ok=True)
        else:
            (d / "owner_decision.json").write_text(json.dumps({"decision": dec, "note": b.get("note", ""), "ts": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1))
            if dec == "rejected": (d / "approval.json").unlink(missing_ok=True)
        return {"ok": True}
    if path == "/api/queue":
        d = db(); res = []
        for tid in b.get("ids", []):
            op = b["op"]; r = d.get(tid)
            if not r: continue
            if op in ("up", "down"):
                np = max(1, min(9, r["priority"] + (-1 if op == "up" else 1))); d.set_priority(tid, np); res.append((tid, True, np))
            elif op == "priority": d.set_priority(tid, max(1, min(9, int(b["priority"])))); res.append((tid, True, b["priority"]))
            else: ok, m = d.owner_op(tid, op); res.append((tid, ok, m))
        return {"results": res}
    if path == "/api/worker":
        if b.get("settings"):
            ok, r = apply_settings(b["settings"])
            if not ok: raise ValueError("; ".join(r))
        ok, out = worker_action(b["action"]); return {"ok": ok, "detail": out, "worker": worker_state()}
    if path == "/api/progress/cancel":
        ok, m = cancel_task(b["task_id"]); return {"ok": ok, "detail": m}
    if path == "/api/comfy":
        ok, r = comfy_action(b.get("action")); return {"ok": ok, "detail": r, "comfyui": comfy_status()}
    if path == "/api/outputs/repair":
        cd = resolve_allowed(b["candidate_dir"])
        if not cd or not (cd.parent / "asset_record.json").exists(): raise ValueError("unknown candidate")
        rec = json.loads((cd.parent / "asset_record.json").read_text(encoding="utf-8"))
        iso = b.get("isolate", "main_subject"); sm = int(b.get("surface_smooth", 1))
        if iso not in ("none", "main_subject") or not 0 <= sm <= 3: raise ValueError("bad repair options")
        try: c = concepts.load_concept(item_rev_dir(rec)); dm = c.get("dimensions_m") or {}; exp = [dm.get("x"), dm.get("y"), dm.get("z")] if dm else None
        except Exception: exp = None
        tid = db().add_followup(item_rev_dir(rec), rec["concept_id"], rec["revision"], rec["content_hash"], "refine",
                                {"candidate_dir": str(cd), "isolate": iso, "surface_smooth": sm, "expected_dims": exp if exp and None not in exp else None,
                                 "max_tris": int(b.get("max_tris", 30000)), "validation_class": rec.get("validation_class")})
        return {"ok": True, "task": tid}
    if path == "/api/settings":
        ok, r = apply_settings(b)
        if not ok: raise ValueError("; ".join(r))
        return {"ok": True, "config": r}
    if path == "/api/gallery/decision":
        if b["decision"] not in ("accept", "reject", "clear"): raise ValueError("bad decision")
        return {"owner": owner_review(b["item"], b["candidate"], b["decision"], b.get("note", ""))}
    if path in ("/api/gallery/correct", "/api/gallery/regenerate"):
        d = item_dir(b["item"]); rec = json.loads((d / "asset_record.json").read_text(encoding="utf-8"))
        kind = "correction" if path.endswith("correct") else "regenerate"
        fb = (b.get("feedback") or "").strip()
        if kind == "correction" and not fb: raise ValueError("write the correction you want")
        tid = db().add_followup(item_rev_dir(rec), rec["concept_id"], rec["revision"], rec["content_hash"], kind, {"item_dir": str(d), "candidate": b.get("candidate"), "feedback": fb})
        return {"task": tid, "note": "queued; the worker processes it when running" + ("" if worker_pid() else " (worker is stopped: press Start)")}
    if path == "/api/gallery/new_revision":
        d = item_dir(b["item"]); rec = json.loads((d / "asset_record.json").read_text(encoding="utf-8")); rd = pathlib.Path(item_rev_dir(rec))
        desc = (rd / "description.md").read_text(encoding="utf-8") if (rd / "description.md").exists() else ""
        desc += "\n\n## Owner change request (%s)\n%s\n" % (time.strftime("%Y-%m-%d"), b.get("feedback", ""))
        nd, rev = new_revision_dir(rec["concept_id"])
        for p in rd.iterdir():
            if p.is_file() and p.name not in ("approval.json", "owner_decision.json", "concept.json", "description.md", "extraction.json"): shutil.copy2(p, nd / p.name)
        c = json.loads((rd / "concept.json").read_text(encoding="utf-8")); c.update(revision=rev, status="Draft", derived_from_revision=rec["revision"])
        (nd / "concept.json").write_text(json.dumps(c, indent=1)); (nd / "description.md").write_text(desc, encoding="utf-8")
        return {"rev_dir": str(nd), "note": "new revision created; it needs owner approval before production"}
    if path == "/api/open":
        if b.get("kind") == "blender_app":
            if IS_WIN: subprocess.Popen([cfg()["blender_exe"]], creationflags=0x00000008)  # your own empty Blender window
            return {"ok": True}
        p = resolve_allowed(b["path"])
        if not p or not p.exists(): raise ValueError("not found")
        if b.get("kind") == "mesh":
            p = resolve_allowed(b["path"])
            if not p or p.suffix.lower() not in (".glb", ".fbx"): raise ValueError("not a mesh")
            if IS_WIN: subprocess.Popen([cfg()["blender_exe"], "--factory-startup", "--python", str(WF / "blender" / "view_mesh.py"), "--", str(p)], creationflags=0x00000008)
            return {"ok": True}
        if b.get("kind") == "blend":
            if p.suffix != ".blend": raise ValueError("not a .blend")
            if IS_WIN: subprocess.Popen([cfg()["blender_exe"], str(p)], creationflags=0x00000008)  # DETACHED: your own Blender window
            return {"ok": True}
        if IS_WIN: os.startfile(str(p if p.is_dir() else p.parent))
        return {"ok": True}
    if path == "/api/supervisor":
        a = b["action"]
        if a in ("enable", "disable"):
            c = cfg(); c.setdefault("studio", {})["supervisor_auto"] = a == "enable"; save_cfg(c); return supervisor_info()
        if a == "interval": ok, r = apply_settings({"supervisor_interval_min": b["minutes"]}); return supervisor_info() if ok else {"error": r}
        if a == "review_now": return review_now()
        if a == "package_now": return {"package": package_now()}
        if a == "mark_reviewed":
            pd = ws() / "supervisor" / safe_name(b["package"]); m = json.loads((pd / "package.json").read_text()); m["status"] = "reviewed"; (pd / "package.json").write_text(json.dumps(m, indent=1)); return {"ok": True}
    if path == "/api/ollama/ensure":
        ok, msg = ensure_private_ollama(); return {"ok": ok, "detail": msg}
    return None


def open_window(url):
    e = edge_exe()
    if e:
        prof = STATE / "edge-profile"; prof.mkdir(exist_ok=True)
        subprocess.Popen([e, "--app=" + url, "--user-data-dir=" + str(prof), "--no-first-run", "--window-size=1500,950"], creationflags=0x00000008 if IS_WIN else 0)
    else:
        import webbrowser; webbrowser.open(url)


def existing_server():
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/ping" % PORT, timeout=2) as r: return json.loads(r.read()).get("app") == "asset-studio"
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--no-window", action="store_true"); ap.add_argument("--idle-exit-min", type=float, default=45)
    ap.add_argument("--init-config", action="store_true", help="add missing Asset Studio defaults to config.json (backup kept) and exit")
    a = ap.parse_args()
    if a.init_config:
        c = cfg(); added = []
        for k, v in DEFAULTS.items():
            if k not in c: c[k] = v; added.append(k)
        if "max_output_gb" not in c.setdefault("limits", {}): c["limits"]["max_output_gb"] = 0; added.append("limits.max_output_gb")
        if "library_root" not in c and (WF / "production-library" / "registry.json").exists(): c["library_root"] = str(WF / "production-library"); added.append("library_root")
        if added: save_cfg(c)
        print("config.json:", "added " + ", ".join(added) if added else "already complete"); return
    url = "http://127.0.0.1:%d/" % PORT
    if existing_server():
        if not a.no_window: open_window(url)
        return
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    (STATE / "server.pid").write_text(str(os.getpid()))
    threading.Thread(target=scheduler, daemon=True).start()
    def idle():
        while True:
            time.sleep(60)
            if a.idle_exit_min and time.time() - LAST_REQ[0] > a.idle_exit_min * 60 and not cfg().get("studio", {}).get("supervisor_auto"):
                srv.shutdown(); return   # the WORKER is a separate process and keeps running
    threading.Thread(target=idle, daemon=True).start()
    if not a.no_window: threading.Timer(0.5, open_window, [url]).start()
    try: srv.serve_forever()
    finally: (STATE / "server.pid").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
