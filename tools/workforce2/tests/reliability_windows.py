"""REAL Windows reliability tests for Workforce 2.0 (real worker processes, real Blender, real Ollama, real nvidia-smi).
Run on the laptop:  python reliability_windows.py [--only S1,S2]   (stdlib only)
Thermal/disk/RAM protections are tested with CONTROLLED TEST SENSOR VALUES (control\\FAKE_SENSORS.json); the GPU is never heated.
Only processes started by this harness / the worker under test are ever killed."""
import sys, os, json, time, sqlite3, subprocess, pathlib, shutil, argparse, hashlib, copy, traceback

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE_CFG = json.load(open(ROOT / "config.json"))
OUT = ROOT / "reports"; OUT.mkdir(exist_ok=True)
TESTBASE = ROOT / "production-test"
RESULTS = []
LOGF = open(OUT / "reliability-windows.log", "w", encoding="utf-8")

PUMP = "A small industrial coolant pump on a rectangular base plate. Cylindrical steel housing and a ribbed blue motor end to end; a flanged inlet pipe rises from the housing and a flanged outlet pipe extends sideways."
WALL = "A modular industrial wall panel, 4 columns by 2 rows of recessed grey panels with dark steel frame ribs and a low trim strip."


def log(m):
    line = "%s %s" % (time.strftime("%H:%M:%S"), m); print(line, flush=True); LOGF.write(line + "\n"); LOGF.flush()


def record(tid, name, ok, detail=""):
    RESULTS.append({"id": tid, "test": name, "ok": bool(ok), "detail": str(detail)[:400]})
    log("%s %s: %s %s" % ("PASS" if ok else "FAIL", tid, name, str(detail)[:200]))


def ps(cmd, timeout=120):
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd], capture_output=True, text=True, timeout=timeout)
    return (r.stdout + r.stderr).strip()


def procs():
    out = ps("Get-CimInstance Win32_Process | Select ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json -Compress")
    try:
        d = json.loads(out); return d if isinstance(d, list) else [d]
    except Exception:
        return []


def alive(pid):
    return any(p["ProcessId"] == pid for p in procs())


def children(pid, name=None):
    return [p for p in procs() if p["ParentProcessId"] == pid and (name is None or (p["Name"] or "").lower() == name)]


def wait_for(pred, timeout, step=1.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if pred(): return True
        except Exception: pass
        time.sleep(step)
    return False


class Env:
    def __init__(self, name, **limits):
        self.name = name; self.ws = TESTBASE / name
        if self.ws.exists(): shutil.rmtree(self.ws, ignore_errors=True)
        (self.ws / "Concepts").mkdir(parents=True)
        self.cfg = copy.deepcopy(BASE_CFG); self.cfg.update(workspace=str(self.ws), concepts_root=str(self.ws / "Concepts"), resource_log_s=5, pause_poll_s=2, idle_poll_s=5)
        self.cfg["limits"].update(limits)
        self.cfgpath = self.ws / "config.json"; json.dump(self.cfg, open(self.cfgpath, "w"), indent=1)
        self.ctl = self.ws / "control"
    def concept(self, cid, desc=PUMP, dims=(1.2, 1.6, 1.1), disposable=True, category="machinery", approve=False, edit_after=False, extra=None):
        d = self.ws / "Concepts" / cid / "revision-001"; d.mkdir(parents=True)
        c = {"id": cid, "revision": 1, "name": cid, "category": category}
        if dims: c["dimensions_m"] = dict(zip("xyz", dims))
        if disposable: c["disposable_test"] = True
        if extra: c.update(extra)
        json.dump(c, open(d / "concept.json", "w")); (d / "description.md").write_text(desc)
        if approve:
            sys.path.insert(0, str(ROOT / "app")); import concepts
            json.dump({"approved_for_production": True, "approved_by": "owner", "concept_id": cid, "revision": 1, "content_hash": concepts.content_hash(d)}, open(d / "approval.json", "w"))
        if edit_after: (d / "description.md").write_text(desc + " EDITED AFTER APPROVAL: add a third pipe.")
        return d
    def db(self):
        p = self.ws / "tasks.db"
        if not p.exists(): return None
        c = sqlite3.connect(str(p)); c.row_factory = sqlite3.Row; return c
    def rows(self):
        c = self.db()
        if not c: return []
        try: return [dict(r) for r in c.execute("SELECT * FROM tasks ORDER BY id")]
        finally: c.close()
    def states(self): return {r["concept_id"]: r["state"] for r in self.rows()}
    def logtext(self):
        p = self.ws / "logs" / "worker.log"
        return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
    def pid(self):
        p = self.ctl / "worker.pid"
        try: return int(p.read_text().strip())
        except Exception: return None
    def start(self, envvars=None):
        env = dict(os.environ); env.update(envvars or {})
        # DEVNULL so the detached worker never holds our pipes open (otherwise we would wait for it to exit)
        p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "Start-Workforce.ps1"), "-Config", str(self.cfgpath)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        try: p.wait(timeout=90)
        except subprocess.TimeoutExpired: log("start script still running after 90 s")
        wait_for(lambda: self.pid() and alive(self.pid()), 30)
        log("start: launcher exit=%s worker pid=%s" % (p.returncode, self.pid())); return p
    def stopscript(self, *flags):
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "Stop-Workforce.ps1"), "-Config", str(self.cfgpath)] + list(flags), capture_output=True, text=True, timeout=120)
        log("stop%s: %s" % (flags, r.stdout.strip()[:200])); return r
    def once(self, envvars=None, timeout=900):
        env = dict(os.environ); env.update(envvars or {})
        t0 = time.time()
        r = subprocess.run([sys.executable, "-u", str(ROOT / "app" / "worker.py"), "--config", str(self.cfgpath), "--once"], capture_output=True, text=True, env=env, timeout=timeout)
        return time.time() - t0, r
    def awaiting(self): return sum(1 for r in self.rows() if r["state"] == "awaiting_review")
    def running_like(self): return [r for r in self.rows() if r["state"] in ("running", "validating", "repairing")]


def user_ollama_listener_pid():
    out = ps("(Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue | Select -First 1).OwningProcess")
    try: return int(out.split()[0])
    except Exception: return None


def start_decoy_blender():
    blender = BASE_CFG["blender_exe"]
    p = subprocess.Popen([blender, "--background", "--factory-startup", "--python-expr", "import time; time.sleep(600)"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(3); return p


OLLAMA_PROC = None
def ensure_ollama():
    """Private localhost-only Ollama (cloud off). Started by this harness if not already up; stopped by it at the end."""
    global OLLAMA_PROC
    import urllib.request
    url = BASE_CFG["ollama_url"]
    try:
        urllib.request.urlopen(url + "/api/version", timeout=2); return
    except Exception: pass
    port = url.rsplit(":", 1)[1]
    env = dict(os.environ, OLLAMA_HOST="127.0.0.1:" + port, OLLAMA_NO_CLOUD="1", OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_NUM_PARALLEL="1")
    OLLAMA_PROC = subprocess.Popen([os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Ollama", "ollama.exe"), "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    wait_for(lambda: urllib.request.urlopen(url + "/api/version", timeout=2), 40)
    log("harness started private Ollama pid=%s" % OLLAMA_PROC.pid)


def cleanup_worker(env):
    env.stopscript("-Emergency")


# ---------------------------------------------------------------- scenarios
def S1():
    e = Env("S1"); [e.concept("PUMP-%d" % i, dims=(1.2 + 0.1 * i, 1.6, 1.1)) for i in range(4)]
    decoy = start_decoy_blender(); uo = user_ollama_listener_pid()
    try:
        e.start(); pid = e.pid()
        ok = wait_for(lambda: pid and alive(pid) and "worker start" in e.logtext(), 30)
        record("T1", "worker startup (script launch, private Ollama, worker alive)", ok, "pid=%s" % pid)
        record("T18a", "worker keeps running after the launcher script exited", alive(pid) if pid else False)
        wait_for(lambda: len(e.rows()) > 0 and "task 1:" in e.logtext(), 60)
        e.stopscript("-Pause"); time.sleep(8)
        a0 = e.awaiting(); starts0 = e.logtext().count(": PUMP-"); time.sleep(30)
        paused_ok = e.awaiting() == a0 and e.logtext().count(": PUMP-") == starts0 and "PAUSED: paused by user" in e.logtext()
        record("T2", "pause (no progress for 30 s, PAUSED logged)", paused_ok, "awaiting %s->%s" % (a0, e.awaiting()))
        e.stopscript("-Resume")
        ok = wait_for(lambda: e.awaiting() > a0 or "RESUMED" in e.logtext(), 90) and wait_for(lambda: e.awaiting() > a0, 120)
        record("T3", "resume (progress continues)", ok, "awaiting=%s" % e.awaiting())
        e.stopscript()  # safe stop
        ok = wait_for(lambda: not alive(pid), 150)
        record("T4", "safe stop (worker exits by itself)", ok and not e.running_like(), "stuck_states=%s" % [r["state"] for r in e.running_like()])
        record("T4b", "stopping did not kill unrelated Blender/Ollama", alive(decoy.pid) and (uo is None or alive(uo)), "decoy=%s user_ollama=%s" % (alive(decoy.pid), uo))
    finally:
        cleanup_worker(e); decoy.kill(); e.stopscript("-StopOllama") if False else None


def S2():
    e = Env("S2"); [e.concept("PUMP-%d" % i, dims=(1.2 + 0.1 * i, 1.6, 1.1)) for i in range(3)]
    decoy = start_decoy_blender(); uo = user_ollama_listener_pid()
    try:
        e.start(); pid = e.pid()
        got = wait_for(lambda: pid and children(pid, "blender.exe"), 120, 0.5)
        kids = [c["ProcessId"] for c in children(pid, "blender.exe")] if got else []
        e.stopscript("-Emergency"); time.sleep(3)
        record("T5", "emergency stop kills worker + its Blender child only", got and not alive(pid) and not any(alive(k) for k in kids) and alive(decoy.pid) and (uo is None or alive(uo)),
               "child_seen=%s worker_alive=%s decoy_alive=%s user_ollama=%s" % (got, alive(pid), alive(decoy.pid), uo))
        interrupted = e.running_like()
        record("T8a", "interrupted Blender job left a recoverable task state", len(interrupted) >= 1, [r["state"] for r in interrupted])
        e.start(); pid2 = e.pid()
        ok = wait_for(lambda: e.awaiting() == 3, 420)
        t = e.logtext()
        record("T7", "recovery after restart (interrupted task returned to pending)", "recovered" in t and ok, "awaiting=%s" % e.awaiting())
        record("T8", "interrupted Blender job completed after restart", ok and all(s == "awaiting_review" for s in e.states().values()), e.states())
        rows = e.rows(); n0 = len(rows); outs0 = sorted(str(p) for p in (e.ws / "awaiting_review").iterdir())
        e.stopscript(); wait_for(lambda: not alive(pid2), 120)
        el, r = e.once(); time.sleep(1)
        outs1 = sorted(str(p) for p in (e.ws / "awaiting_review").iterdir())
        record("T12", "no duplicate production (rerun creates no new tasks/outputs; 1 row per concept)", len(e.rows()) == n0 == len({r["concept_id"] for r in e.rows()}) and outs0 == outs1 and el < 60, "rows=%s rerun=%.1fs" % (len(e.rows()), el))
    finally:
        cleanup_worker(e); decoy.kill()


def S3():
    e = Env("S3"); [e.concept("PUMP-%d" % i, dims=(1.2 + 0.1 * i, 1.6, 1.1)) for i in range(3)]
    e.start(); pid = e.pid()
    wait_for(lambda: e.running_like(), 90, 0.5)
    ps("Stop-Process -Id %d -Force" % pid); time.sleep(2)  # unexpected termination: NOT via our stop script
    record("T6", "unexpected worker termination leaves recoverable state", not alive(pid) and len(e.running_like()) >= 1, [r["state"] for r in e.running_like()])
    time.sleep(15)  # let any orphaned Blender finish by itself
    e.start(); ok = wait_for(lambda: e.awaiting() == 3, 420)
    record("T7b", "recovery after unexpected termination (all tasks finish exactly once)", ok and len(e.rows()) == 3, e.states())
    cleanup_worker(e)


def S4():
    e = Env("S4")
    e.concept("TEST-APPROVED", disposable=False, approve=True)               # test fixture inside the isolated test workspace only
    e.concept("TEST-OUTDATED", disposable=False, approve=True, edit_after=True)
    e.concept("TEST-UNAUTH", disposable=False)
    e.concept("TEST-CREATURE", desc="A hunched pale blind creature with long arms, claws and a split jaw.", category="creature", dims=(0.9, 0.7, 1.8))
    el, r = e.once(); s = e.states(); rows = {x["concept_id"]: x for x in e.rows()}
    record("T9a", "properly hash-approved concept is accepted and produced", s.get("TEST-APPROVED") == "awaiting_review", s.get("TEST-APPROVED"))
    record("T9", "outdated approval rejected", s.get("TEST-OUTDATED") == "blocked" and "outdated" in (rows["TEST-OUTDATED"]["error"] or ""), rows["TEST-OUTDATED"]["error"])
    record("T9b", "unauthorized concept rejected", s.get("TEST-UNAUTH") == "blocked", rows["TEST-UNAUTH"]["error"])
    record("T16", "unsupported (creature) task safely skipped, queue continued", s.get("TEST-CREATURE") == "blocked" and s.get("TEST-APPROVED") == "awaiting_review", rows["TEST-CREATURE"]["error"])


def S5():
    e = Env("S5"); e.concept("IMPOSSIBLE", dims=(9.0, 9.0, 9.0))
    el, r = e.once(); row = e.rows()[0]
    n = len(list((e.ws / "output" / "IMPOSSIBLE" / "rev-001").glob("attempt-*")))
    record("T10", "automatic retries bounded (max_repair_attempts+1 generations then failed)", row["state"] == "failed" and n == BASE_CFG["max_repair_attempts"] + 1, "attempt dirs=%d state=%s %.0fs" % (n, row["state"], el))


def S6():
    e = Env("S6"); e.concept("PUMP-T")
    el, r = e.once({"WF_BLENDER_TIMEOUT_S": "2"}); row = e.rows()[0]
    left = [p for p in procs() if (p["Name"] or "").lower() == "blender.exe" and "factory-startup" in (p["CommandLine"] or "") and "gen.py" in (p["CommandLine"] or "")]
    hist = e.logtext()
    record("T11", "Blender timeout kills the process, task fails cleanly, no leftover Blender", row["state"] == "failed" and "TIMEOUT" in (row["error"] or "") and not left and el < 600, "state=%s err=%s leftover=%d %.0fs" % (row["state"], (row["error"] or "")[:100], len(left), el))


def S7():
    e = Env("S7"); [e.concept("PUMP-%d" % i, dims=(1.2 + 0.1 * i, 1.6, 1.1)) for i in range(4)]
    e.start({"WF_MAX_HOURS": "0.008"}); pid = e.pid(); t0 = time.time()
    ok = wait_for(lambda: not alive(pid), 180)
    record("T13", "maximum runtime enforced (worker exits itself, ~29 s limit)", ok and "stop requested or time limit reached" in e.logtext(), "exited after %.0fs, states=%s" % (time.time() - t0, e.states()))


def sensor_test(tid, name, fake, expect):
    e = Env("S8_" + tid); [e.concept("PUMP-%d" % i, dims=(1.2 + 0.1 * i, 1.6, 1.1)) for i in range(3)]
    e.start(); pid = e.pid(); wait_for(lambda: "task 1:" in e.logtext(), 60)
    e.ctl.mkdir(exist_ok=True); json.dump(fake, open(e.ctl / "FAKE_SENSORS.json", "w")); time.sleep(10)
    a0 = e.awaiting(); st0 = e.logtext().count(": PUMP-"); time.sleep(25)
    paused = expect in e.logtext() and e.awaiting() == a0 and e.logtext().count(": PUMP-") == st0
    os.remove(e.ctl / "FAKE_SENSORS.json")
    resumed = wait_for(lambda: "RESUMED" in e.logtext() and e.awaiting() > a0, 150)
    record(tid, name, paused and resumed, "paused=%s resumed=%s awaiting=%s" % (paused, resumed, e.awaiting()))
    if tid == "T16":
        t = e.logtext(); import re
        m = re.search(r"RES gpu_temp=(\d+)C vram=(\d+)MiB free_ram=(\d+)MB free_disk=([\d.]+)GB", t)
        record("T17", "real GPU/VRAM/RAM/disk monitoring logged", bool(m), m.group(0) if m else "no RES line")
    cleanup_worker(e)


def S8():
    sensor_test("T16", "thermal protection pauses at limit (controlled test sensor 90 C) and resumes", {"gpu_temp_c": 90}, "PAUSED: GPU temp 90C")
    sensor_test("T14", "storage limit pauses (test sensor 1 GB free) and resumes", {"free_disk_gb": 1}, "PAUSED: free disk 1 GB")
    sensor_test("T15", "memory limit pauses (test sensor 500 MB free) and resumes", {"free_ram_mb": 500}, "PAUSED: free RAM 500 MB")


SCEN = {"S1": S1, "S2": S2, "S3": S3, "S4": S4, "S5": S5, "S6": S6, "S7": S7, "S8": S8}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--only"); a = ap.parse_args()
    names = a.only.split(",") if a.only else list(SCEN)
    t0 = time.time(); ensure_ollama()
    for n in names:
        log("=== scenario %s" % n)
        try: SCEN[n]()
        except Exception as ex:
            record(n + "-HARNESS", "scenario crashed", False, traceback.format_exc()[-300:])
    json.dump({"when": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.time() - t0), "results": RESULTS}, open(OUT / "reliability-windows.json", "w"), indent=1)
    if OLLAMA_PROC: OLLAMA_PROC.kill(); log("stopped harness-started Ollama")
    log("SUMMARY %d/%d passed" % (sum(r["ok"] for r in RESULTS), len(RESULTS)))
