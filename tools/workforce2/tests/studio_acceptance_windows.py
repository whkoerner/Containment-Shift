"""REAL Windows acceptance test for Asset Studio (laptop: real Ollama, real Blender, real worker processes, real PowerShell controls).
Uses a SEPARATE disposable workspace (production-studio-acceptance) and its own app port, so the owner's production queue is untouched.
Fixtures are earlier disposable test renders/references already on the laptop. The one non-disposable 'owner approval' is a TEST FIXTURE
approval typed by this harness through the same API the owner uses; it is not an owner decision about any real concept.
    python tests/studio_acceptance_windows.py [--only P1,P2,...]
Writes reports/studio-acceptance/RESULTS.md and results.json."""
import sys, os, json, time, re, shutil, subprocess, pathlib, urllib.request, urllib.parse, hashlib, argparse, traceback

WF = pathlib.Path(__file__).resolve().parent.parent
ACC = WF / "production-studio-acceptance"; REP = WF / "reports" / "studio-acceptance"; REP.mkdir(parents=True, exist_ok=True)
PORT = 8799; B = "http://127.0.0.1:%d" % PORT; NOWIN = 0x08000000
PY = sys.executable
RESULTS = []; T0 = time.time()
FIX = {"pump_ref": WF / "production/Concepts/TEST-PUMP-IMG-001/revision-001/ref_pump.png",
       "pump_front": WF / "production/awaiting_review/TEST-PUMP-IMG-001_r001/TEST_PUMP_IMG_001_r001_front.png",
       "pump_side": WF / "production/awaiting_review/TEST-PUMP-IMG-001_r001/TEST_PUMP_IMG_001_r001_side.png",
       "pump_3q": WF / "production/awaiting_review/TEST-PUMP-IMG-001_r001/TEST_PUMP_IMG_001_r001_three_quarter.png",
       "wall_3q": WF / "production/awaiting_review/TEST-WALL-001_r001/TEST_WALL_001_r001_three_quarter.png",
       "board": WF / "production/Concepts/TEST-ENT-001/revision-001/ref_package.png"}


def log(m):
    line = "%7.1fs %s" % (time.time() - T0, m); print(line, flush=True)
    with open(REP / "progress.log", "a", encoding="utf-8") as f: f.write(line + "\n")


def record(tid, name, ok, detail=""):
    RESULTS.append({"id": tid, "name": name, "pass": bool(ok), "detail": str(detail)[:1500], "t": round(time.time() - T0, 1)})
    log("%s %s: %s  %s" % ("PASS" if ok else "FAIL", tid, name, str(detail)[:300]))
    json.dump(RESULTS, open(REP / "results.json", "w"), indent=1)


# ------------------------------------------------------------------ app server (real process)
SERVER = {"p": None, "token": None}


def start_server():
    env = dict(os.environ, STUDIO_CONFIG=str(ACC / "config.json"), STUDIO_PORT=str(PORT))
    SERVER["p"] = subprocess.Popen([PY, str(WF / "studio" / "server.py"), "--no-window", "--idle-exit-min", "0"], env=env, stdout=subprocess.DEVNULL,
                                   stderr=open(REP / "server.stderr.log", "a"), creationflags=NOWIN)
    for _ in range(40):
        try:
            with urllib.request.urlopen(B + "/", timeout=2) as r: html = r.read().decode()
            SERVER["token"] = re.search(r'const TOKEN="([^"]+)"', html).group(1); return SERVER["p"].pid
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("server did not start")


def kill_server():
    subprocess.run(["taskkill", "/PID", str(SERVER["p"].pid), "/F"], capture_output=True, creationflags=NOWIN); SERVER["p"].wait(10)


def api(path, body=None, raw=None, timeout=120):
    h = {"X-Studio-Token": SERVER["token"]}
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if body is not None: h["Content-Type"] = "application/json"
    req = urllib.request.Request(B + path, data=data, headers=h, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"_http": e.code, **json.loads(e.read() or b"{}")}


def upload(batch, name, path): return api("/api/upload?batch=%s&path=%s" % (batch, urllib.parse.quote(name)), raw=pathlib.Path(path).read_bytes())


def wait_job(jid, timeout=600):
    t = time.time()
    while time.time() - t < timeout:
        j = api("/api/job?id=" + jid)
        if j["status"] != "running": return j
        time.sleep(2)
    return {"status": "timeout"}


def concepts_by_name():
    return {c["concept"].get("name"): c for c in api("/api/concepts") if "concept" in c}


def ps_children(pid):
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"ParentProcessId=%d\" | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress" % pid],
                         capture_output=True, text=True, creationflags=NOWIN, timeout=30).stdout.strip()
    if not out: return []
    j = json.loads(out); return j if isinstance(j, list) else [j]


def blender_pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq blender.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True, creationflags=NOWIN).stdout
    return {int(l.split('","')[1]) for l in out.splitlines() if l.startswith('"blender')}


def user_ollama_up():
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=3): return True
    except Exception: return False


def wlog():
    p = ACC / "prod" / "logs" / "worker.log"
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def wait_worker(state="stopped", timeout=1500, poll=None):
    t = time.time()
    while time.time() - t < timeout:
        s = api("/api/state")["worker"]
        if poll: poll(s)
        if s["state"] == state: return s
        time.sleep(3)
    return api("/api/state")["worker"]


def tasks(): return api("/api/tasks")


def set_cfg(**kw):
    c = json.loads((ACC / "config.json").read_text()); c.update(kw); (ACC / "config.json").write_text(json.dumps(c, indent=2))


def new_practice(name, img, dims, category="machinery", batch=None):
    batch = batch or "p-" + re.sub(r"\W", "", name)[:20]
    upload(batch, pathlib.Path(img).name, img)
    g = api("/api/inbox/suggest", {"batch": batch, "mode": "one"})["groups"]
    r = api("/api/concepts/create", {"batch": batch, "groups": [dict(g[0], name=name, disposable=True)]})["created"][0]
    api("/api/concepts/save", {"rev_dir": r["rev_dir"], "fields": {"category": category, "dimensions_m": dict(zip("xyz", dims)), "candidate_variants": 1,
                                                                   "description": "Disposable practice task for the Asset Studio acceptance test. " + name}})
    return r


# ------------------------------------------------------------------ phases
def p1_import():
    b = "single"; r = upload(b, "coolant_pump_concept.png", FIX["pump_ref"])
    g = api("/api/inbox/suggest", {"batch": b, "mode": "auto"}); c = api("/api/concepts/create", {"batch": b, "groups": [dict(g["groups"][0], name="ACC single pump")]})
    cv = concepts_by_name().get("ACC single pump")
    src_sha = hashlib.sha256(FIX["pump_ref"].read_bytes()).hexdigest()
    stored = pathlib.Path(cv["original_images"][0]) if cv else None
    record("A1", "import one concept image", cv and stored and hashlib.sha256(stored.read_bytes()).hexdigest() == src_sha,
           "%s; original stored byte-identical" % (cv and cv["id"]))
    b = "views"
    for k, n in (("pump_front", "pump_front.png"), ("pump_side", "pump_side.png"), ("pump_3q", "pump_three-quarter.png")): upload(b, n, FIX[k])
    g = api("/api/inbox/suggest", {"batch": b, "mode": "auto"})
    ok = len(g["groups"]) == 1 and len(g["groups"][0]["files"]) == 3
    api("/api/concepts/create", {"batch": b, "groups": [dict(g["groups"][0], name="ACC pump three views")]})
    record("A2", "multiple reference views of one asset grouped into one concept", ok, g)
    b = "independent"
    for i, k in enumerate(("pump_ref", "wall_3q", "board")): upload(b, "ChatGPT Image Dec 18, 2026, 01_%02d_00 AM.png" % i, FIX[k])
    g = api("/api/inbox/suggest", {"batch": b, "mode": "auto"}); gi = api("/api/inbox/suggest", {"batch": b, "mode": "independent"})
    ok = len(g["groups"]) == 3 and len(gi["groups"]) == 3
    names = ["ACC indep pump", "ACC indep wall", "ACC Bellows board"]
    api("/api/concepts/create", {"batch": b, "groups": [dict(x, name=names[i], disposable=(i > 0)) for i, x in enumerate(gi["groups"])]})
    record("A3", "batch of independent concepts -> separate jobs (generic ChatGPT names kept apart)", ok, {"auto": [x["files"] for x in g["groups"]], "note": g.get("note")})
    # vision grouping suggestion on a mixed batch (informational + check)
    b = "mixed"
    for n, k in (("a.png", "pump_front"), ("b.png", "wall_3q"), ("c.png", "pump_side")): upload(b, n, FIX[k])
    j = wait_job(api("/api/inbox/vision_group", {"batch": b})["job"])
    gs = [sorted(x["files"]) for x in (j.get("result") or {}).get("groups", [])]
    record("A3b", "Ollama grouping suggestion (pump views together, wall apart)", ["a.png", "c.png"] in gs and ["b.png"] in gs, {"groups": gs, "s": j.get("seconds"), "err": j.get("error")})


def p2_extract_edit_approve():
    cs = concepts_by_name(); board = cs["ACC Bellows board"]
    j = wait_job(api("/api/concepts/extract", {"rev_dir": board["rev_dir"]})["job"], 900)
    res = (j.get("result") or {}).get("result") or {}
    txt = (res.get("visible_text") or "") + " " + str(res.get("concept_name"))
    record("A4", "extract description from a concept image with the local vision model", j["status"] == "done" and "bellows" in txt.lower(),
           {"seconds": j.get("seconds"), "name": res.get("concept_name"), "category": res.get("asset_category"), "text_chars": len(res.get("visible_text") or ""),
            "dims": res.get("dimensions_m"), "conflicts": res.get("conflicts"), "error": j.get("error")})
    json.dump(j, open(REP / "extraction_bellows.json", "w"), indent=1)
    before = json.loads((pathlib.Path(board["rev_dir"]) / "concept.json").read_text())
    s = api("/api/concepts/save", {"rev_dir": board["rev_dir"], "fields": {"name": "ACC Bellows board", "category": "creature", "dimensions_m": {"x": 2.4, "y": 1.4, "z": 1.2},
                                                                          "required_features": "ringed maw\ndorsal spines\nventral bellows sacs"}})
    after = json.loads((pathlib.Path(s["rev_dir"]) / "concept.json").read_text())
    orig = pathlib.Path(board["original_images"][0])
    record("A5", "edit incorrect extracted information (saved, original artwork unchanged)", s.get("ok") and after["dimensions_m"]["x"] == 2.4 and after["category"] == "creature"
           and hashlib.sha256(orig.read_bytes()).hexdigest() == hashlib.sha256(FIX["board"].read_bytes()).hexdigest(), {"before_category": before.get("category"), "after": after.get("category")})
    pump = cs["ACC pump three views"]; single = cs["ACC single pump"]
    for c in (pump, single):
        api("/api/concepts/save", {"rev_dir": c["rev_dir"], "fields": {"category": "machinery", "dimensions_m": {"x": 1.195, "y": 1.6, "z": 1.195}, "candidate_variants": 2,
                                                                       "description": "Test fixture: industrial coolant pump on a base plate with flanged inlet and outlet pipes."}})
    wrong = api("/api/concepts/approve", {"items": [{"rev_dir": pump["rev_dir"], "typed": "WRONG"}]})
    a = api("/api/concepts/approve", {"items": [{"rev_dir": pump["rev_dir"], "typed": pump["id"]}]})
    v = api("/api/concept?rev_dir=" + urllib.parse.quote(pump["rev_dir"]))
    record("A6", "owner approval (hash-bound; wrong typed ID refused) [TEST FIXTURE approval typed by the harness]", wrong.get("_http") == 400 and v["eligible"] and v["status"] == "Approved for production", v["eligibility"])
    wall = cs["ACC indep wall"]
    api("/api/concepts/save", {"rev_dir": wall["rev_dir"], "fields": {"category": "modular wall panel", "dimensions_m": {"x": 3.0, "y": 0.2, "z": 2.8}, "candidate_variants": 2,
                                                                      "description": "Disposable practice: framed industrial wall panel module with ribs."}})


def p3_run_background():
    set_cfg(supervisor_interval_min=1)   # TEST ONLY: one-minute package interval to observe 'hourly' packages within the run
    seen = {"stages": set(), "renders": 0, "spec": False, "paused": False}
    def poll(s):
        L = api("/api/live")
        if L.get("task"):
            seen["stages"].add((L["worker"]["status"] or {}).get("stage")); seen["renders"] = max(seen["renders"], len(L.get("renders") or [])); seen["spec"] |= bool(L.get("spec"))
    r = api("/api/worker", {"action": "start", "settings": {"view_mode": "background", "candidate_variants": 2, "exit_when_queue_empty": True, "max_hours": 1}})
    record("A8", "Start runs the real worker (Start-Workforce.ps1)", r["ok"] and r["worker"]["pid"], r["detail"][-300:])
    # pause/resume once it is busy
    t = time.time()
    while time.time() - t < 300 and not any(x["state"] in ("running", "validating", "repairing") for x in tasks()): time.sleep(2)
    api("/api/worker", {"action": "pause"}); t = time.time()
    while time.time() - t < 400 and "PAUSED: paused by user" not in wlog(): poll(api("/api/state")["worker"]); time.sleep(3)
    st = api("/api/state")["worker"]["state"]; paused_ok = "PAUSED: paused by user" in wlog() and st == "paused"
    time.sleep(10); n1 = len(wlog()); time.sleep(10); quiet = len(wlog()) - n1 < 200
    api("/api/worker", {"action": "resume"}); t = time.time()
    while time.time() - t < 60 and "RESUMED" not in wlog(): time.sleep(2)
    record("A9", "pause and resume control the real worker", paused_ok and quiet and "RESUMED" in wlog(), {"state_while_paused": st})
    # close and reopen the app while the worker runs
    wp = api("/api/state")["worker"]["pid"]; kill_server(); time.sleep(4)
    alive = bool(subprocess.run(["tasklist", "/FI", "PID eq %s" % wp], capture_output=True, text=True, creationflags=NOWIN).stdout.count(str(wp)))
    start_server(); s2 = api("/api/state")["worker"]
    record("A16", "closing the app does not stop the worker; reopening recovers real status", alive and s2["pid"] == wp and s2["state"] in ("running", "paused"), {"worker_pid": wp, "after_reopen": s2["state"], "stage": (s2["status"] or {}).get("stage")})
    s = wait_worker("stopped", 2400, poll)
    T = {x["concept_id"]: x for x in tasks() if (x.get("kind") or "produce") == "produce"}
    cs = concepts_by_name(); pid_ = cs["ACC pump three views"]["id"]; wid = cs["ACC indep wall"]["id"]; sid = cs["ACC single pump"]["id"]
    record("A13", "Live Preview data during production (stage, renders, Ollama instructions)", len(seen["stages"] - {None}) >= 3 and seen["renders"] > 0 and seen["spec"], {"stages": sorted(x for x in seen["stages"] if x)})
    record("A14", "background production of the approved concept", T.get(pid_, {}).get("state") == "awaiting_review", T.get(pid_))
    record("A7", "unapproved concept refused; practice concept runs without approval", "no approval.json" in (T.get(sid, {}).get("error") or "") and T.get(wid, {}).get("state") in ("awaiting_review", "failed", "blocked"),
           {"unapproved": T.get(sid, {}).get("error"), "practice_state": T.get(wid, {}).get("state"), "practice_error": T.get(wid, {}).get("error")})
    g = api("/api/gallery"); it = [x for x in g if x["record"]["concept_id"] == pid_]
    c0 = it[0]["candidates"] if it else []
    record("A17", "view completed assets (candidates with front/side/rear/three-quarter renders, dims, tris, validation)", c0 and all(len(c["renders"]) >= 4 for c in c0 if c["valid"]) and any(c["valid"] for c in c0),
           [{k: c.get(k) for k in ("name", "valid", "dims_m", "tris", "seconds")} for c in c0])
    pk = api("/api/supervisor")
    record("A19", "periodic supervisor review packages written (interval shortened to 1 min for the test)", len(pk["packages"]) >= 2, {"packages": [p["name"] for p in pk["packages"][:5]], "cli": pk["cli"]})
    record("A20", "production completes with no Claude involvement", "claude" not in wlog().lower() and T.get(pid_, {}).get("state") == "awaiting_review", "Claude CLI on this PC: %s" % pk["cli"])


def p4_corrections():
    g = api("/api/gallery"); pid_ = concepts_by_name()["ACC pump three views"]["id"]
    it = [x for x in g if x["record"]["concept_id"] == pid_][0]
    r1 = api("/api/gallery/correct", {"item": it["item"], "candidate": "candidate_1", "feedback": "Make it look more worn and rusty."})
    r2 = api("/api/gallery/correct", {"item": it["item"], "candidate": "candidate_1", "feedback": "Add a second motor stacked on top and a ladder."})
    r3 = api("/api/gallery/regenerate", {"item": it["item"], "candidate": "candidate_1"})
    api("/api/gallery/decision", {"item": it["item"], "candidate": "candidate_2", "decision": "reject", "note": "test"})
    api("/api/worker", {"action": "start", "settings": {"view_mode": "background", "exit_when_queue_empty": True}}); wait_worker("stopped", 1500)
    T = {x["id"]: x for x in tasks()}
    a, b, c = T.get(r1["task"], {}), T.get(r2["task"], {}), T.get(r3["task"], {})
    record("A18", "submit corrections: permitted change produced; creative change refused (needs new revision); regeneration produced",
           a.get("state") == "awaiting_review" and b.get("state") == "blocked" and c.get("state") == "awaiting_review",
           {"worn": [a.get("state"), (a.get("error") or "")[:200]], "second_motor": [b.get("state"), (b.get("error") or "")[:200]], "regen": [c.get("state"), (c.get("error") or "")[:200]]})


def p5_live_blender():
    r = new_practice("ACC live pump", FIX["pump_3q"], (1.195, 1.6, 1.195))
    before = blender_pids(); seen = {"gui": None}
    open(REP / "LIVE_BLENDER_NOW", "w").write(time.strftime("%H:%M:%S"))
    api("/api/worker", {"action": "start", "settings": {"view_mode": "live", "live_step_delay_s": 2.0, "candidate_variants": 1, "exit_when_queue_empty": True}})
    def poll(s):
        if s["pid"] and seen["gui"] is None:
            for ch in ps_children(s["pid"]):
                cl = ch.get("CommandLine") or ""
                if "gen.py" in cl: seen["gui"] = "--background" not in cl; seen["cmd"] = cl[:300]
    wait_worker("stopped", 1500, poll)
    (REP / "LIVE_BLENDER_NOW").unlink(missing_ok=True)
    tid = [x for x in tasks() if x["concept_id"] == r["id"]][0]
    out = pathlib.Path(tid["outdir"] or ".")
    st = sorted(out.rglob("live_stages.json")); stages = json.loads(st[0].read_text()) if st else []
    record("A12", "Live Blender: a VISIBLE Blender window runs the trusted generator step by step", seen["gui"] is True and sum(1 for s in stages if s["stage"].startswith("component placed")) >= 5 and tid["state"] == "awaiting_review",
           {"gui_process": seen.get("cmd"), "stages": len(stages), "state": tid["state"], "error": tid.get("error")})


def p6_emergency_recovery():
    r = new_practice("ACC emergency pump", FIX["pump_front"], (1.195, 1.6, 1.195))
    set_cfg(view_mode="background")
    other = blender_pids(); uo = user_ollama_up()
    api("/api/worker", {"action": "start", "settings": {"view_mode": "background", "exit_when_queue_empty": True}})
    wp = api("/api/state")["worker"]["pid"]; t = time.time(); child = None
    while time.time() - t < 600:
        ch = [c for c in ps_children(wp) if (c.get("Name") or "").lower().startswith("blender")]
        if ch: child = ch[0]["ProcessId"]; break
        time.sleep(1)
    e = api("/api/worker", {"action": "emergency"}); time.sleep(3)
    gone = wp not in blender_pids() and not subprocess.run(["tasklist", "/FI", "PID eq %d" % wp], capture_output=True, text=True, creationflags=NOWIN).stdout.count(str(wp))
    child_gone = child is None or child not in blender_pids()
    record("A11", "emergency stop kills the worker and its own Blender job only", e["ok"] and gone and child_gone and other <= blender_pids() and (user_ollama_up() == uo),
           {"worker": wp, "blender_child": child, "other_blender_before": sorted(other), "other_blender_after": sorted(blender_pids()), "user_ollama_unchanged": user_ollama_up() == uo})
    api("/api/worker", {"action": "start", "settings": {"view_mode": "background", "exit_when_queue_empty": True}}); wait_worker("stopped", 1500)
    tid = [x for x in tasks() if x["concept_id"] == r["id"]][0]
    record("A15", "persistent queue recovery after emergency stop", "recovered 1 interrupted task" in wlog() and tid["state"] == "awaiting_review", {"state": tid["state"]})


def p7_safe_stop():
    r = new_practice("ACC safe stop pump", FIX["pump_side"], (1.195, 1.6, 1.195))
    api("/api/worker", {"action": "start", "settings": {"view_mode": "background", "exit_when_queue_empty": True}})
    t = time.time()
    while time.time() - t < 600 and not any(x["concept_id"] == r["id"] and x["state"] in ("running", "validating") for x in tasks()): time.sleep(1)
    api("/api/worker", {"action": "stop"}); s = wait_worker("stopped", 600)
    tid = [x for x in tasks() if x["concept_id"] == r["id"]][0]
    record("A10", "safe stop: worker exits at the next safe step; task state preserved (pending or finished, never stuck 'running')",
           s["state"] == "stopped" and tid["state"] in ("pending", "awaiting_review") and "stop requested" in wlog(), {"task_state": tid["state"]})


def p8_limits():
    ctl = ACC / "prod" / "control"; ctl.mkdir(parents=True, exist_ok=True)
    api("/api/settings", {"limits": {"max_output_gb": 50}})   # set before start: the worker reads limits when it starts
    (ctl / "FAKE_SENSORS.json").write_text(json.dumps({"gpu_temp_c": 95}))
    api("/api/worker", {"action": "start", "settings": {"view_mode": "background", "exit_when_queue_empty": True}})
    t = time.time()
    while time.time() - t < 90 and "PAUSED: GPU temp 95C" not in wlog(): time.sleep(2)
    hot = "PAUSED: GPU temp 95C" in wlog()
    (ctl / "FAKE_SENSORS.json").write_text(json.dumps({"output_gb": 999}))
    t = time.time()
    while time.time() - t < 150 and "storage limit" not in wlog(): time.sleep(2)
    storage = "storage limit" in wlog()
    (ctl / "FAKE_SENSORS.json").unlink(); api("/api/settings", {"limits": {"max_output_gb": 0}}); s = wait_worker("stopped", 900)
    record("A21a", "thermal and storage limits pause the worker (controlled TEST sensor values; GPU never heated)", hot and storage, {"thermal": hot, "storage": storage})
    # runtime limit: idle worker with 3-minute max runtime and queue-empty exit disabled must stop on the time limit
    api("/api/worker", {"action": "start", "settings": {"view_mode": "background", "exit_when_queue_empty": False, "max_hours": 0.05}})
    s = wait_worker("stopped", 600)
    record("A21b", "maximum runtime enforced (0.05 h)", "stop requested or time limit reached" in wlog().split("max_hours=0.05")[-1], s["state"])
    api("/api/settings", {"max_hours": 8, "exit_when_queue_empty": True})


PHASES = [("P1", p1_import), ("P2", p2_extract_edit_approve), ("P3", p3_run_background), ("P4", p4_corrections), ("P5", p5_live_blender),
          ("P6", p6_emergency_recovery), ("P7", p7_safe_stop), ("P8", p8_limits)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--only", default=""); ap.add_argument("--fresh", action="store_true"); a = ap.parse_args()
    if a.fresh and ACC.exists(): shutil.rmtree(ACC)
    (ACC / "prod").mkdir(parents=True, exist_ok=True)
    if not (ACC / "config.json").exists():
        c = json.loads((WF / "config.json").read_text())
        c.update(workspace=str(ACC / "prod"), concepts_root=str(ACC / "prod" / "Concepts"), candidate_variants=2, quality_profile="fast", max_hours=1, idle_poll_s=5, exit_when_queue_empty=True, view_mode="background")
        (ACC / "config.json").write_text(json.dumps(c, indent=2))
    (REP / "progress.log").write_text("")
    log("server pid %d; workspace %s" % (start_server(), ACC))
    only = set(x for x in a.only.split(",") if x)
    for name, fn in PHASES:
        if only and name not in only: continue
        log("== phase %s" % name)
        try: fn()
        except Exception as e:
            record(name, "phase crashed", False, traceback.format_exc()[-1200:])
            try: api("/api/worker", {"action": "emergency"})
            except Exception: pass
    try:
        if api("/api/state")["worker"]["state"] != "stopped": api("/api/worker", {"action": "stop"}); wait_worker("stopped", 600)
        api("/api/worker", {"action": "stop_ollama"})
    except Exception: pass
    kill_server()
    lines = ["# Asset Studio acceptance (REAL Windows laptop run)", "", "Started %s, %.0f s. Workspace %s (disposable)." % (time.strftime("%Y-%m-%d %H:%M", time.localtime(T0)), time.time() - T0, ACC), "",
             "| id | check | result | detail |", "|---|---|---|---|"]
    for r in RESULTS: lines.append("| %s | %s | %s | %s |" % (r["id"], r["name"], "PASS" if r["pass"] else "FAIL", r["detail"][:300].replace("|", "/").replace("\n", " ")))
    lines.append(""); lines.append("PASS %d / %d" % (sum(r["pass"] for r in RESULTS), len(RESULTS)))
    (REP / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8"); log("DONE " + lines[-1])


if __name__ == "__main__":
    main()
