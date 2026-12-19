"""Containment Shift Workforce 2.0 - autonomous reference-guided production worker.

Ollama (local, 127.0.0.1) interprets references and emits STRUCTURED numeric specs. Only trusted Blender generators
(blender/gen.py) run, headless, with those validated numbers. No model-written code is ever executed.
Pipeline per task: eligibility -> interpret references -> spec -> validate spec -> generate -> render -> validate -> bounded repair
-> reference comparison -> evidence + supervisor package.
Usage:  python worker.py --config config.json [--once]
"""
import sys, os, json, time, base64, subprocess, shutil, pathlib, argparse, urllib.request, traceback, ctypes

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "blender"))
import concepts, wfdb, supervisor, hybrid, comfy_worker
import random as _random
from gen import SCHEMA, validate_params, fit_params, predict_dims  # pure-python part of the trusted generator module (bpy imported lazily)


# ------------------------------------------------------------------ Ollama
class Ollama:
    def __init__(self, url, timeout=600):
        assert url.startswith("http://127.0.0.1") or url.startswith("http://localhost"), "Ollama must be localhost"
        self.url, self.timeout = url.rstrip("/"), timeout

    def chat(self, model, messages, schema=None, images=None, num_ctx=8192, temperature=0.2):
        if images:
            messages = [dict(m) for m in messages]
            messages[-1]["images"] = [base64.b64encode(open(p, "rb").read()).decode() for p in images]
        body = {"model": model, "messages": messages, "stream": False, "think": False, "keep_alive": "10m",
                "options": {"num_ctx": num_ctx, "temperature": temperature}}
        if schema: body["format"] = schema
        req = urllib.request.Request(self.url + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            d = json.loads(r.read())
        return d["message"]["content"]

    def chat_json(self, model, messages, schema, images=None, tries=2, temperature=0.2):
        last = None
        for _ in range(tries):
            txt = self.chat(model, messages, schema=schema, images=images, temperature=temperature)
            try:
                return json.loads(txt)
            except Exception as e:
                last = e; messages = messages + [{"role": "assistant", "content": txt}, {"role": "user", "content": "That was not valid JSON. Reply with ONLY the JSON object."}]
        raise ValueError("model did not return valid JSON: %r" % last)


# ------------------------------------------------------------------ resources / control
def pid_alive(pid):
    try:
        if os.name == "nt":
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if not h: return False
            code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(h)
            return code.value == 259
        os.kill(int(pid), 0); return True
    except Exception:
        return False


def fake_sensors(workspace):
    """Controlled TEST sensor values (never used in normal operation): <workspace>/control/FAKE_SENSORS.json
    e.g. {"gpu_temp_c": 90, "free_disk_gb": 1, "free_ram_mb": 500}"""
    try:
        return json.load(open(pathlib.Path(workspace) / "control" / "FAKE_SENSORS.json"))
    except Exception:
        return {}


def gpu_stats():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=8).stdout.strip().splitlines()[0]
        t, u, tot = [int(x) for x in o.split(",")]
        return {"temp_c": t, "vram_used_mib": u, "vram_total_mib": tot}
    except Exception:
        return {}


def ram_free_mb():
    try:
        class MS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                        ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("x1", ctypes.c_ulonglong), ("x2", ctypes.c_ulonglong), ("x3", ctypes.c_ulonglong)]
        m = MS(); m.l = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return int(m.ap / 1048576)
    except Exception:
        try:
            for ln in open("/proc/meminfo"):
                if ln.startswith("MemAvailable"): return int(ln.split()[1]) // 1024
        except Exception: pass
    return None


class Control:
    def __init__(self, cfg, log):
        self.dir = pathlib.Path(cfg["workspace"]) / "control"; self.dir.mkdir(parents=True, exist_ok=True)
        self.cfg, self.log = cfg, log
        self.t0 = time.time()

    def stop_requested(self):
        return (self.dir / "STOP").exists() or (time.time() - self.t0) > self.cfg["max_hours"] * 3600

    def cancel_requested(self, tid):
        """Owner pressed Cancel for this task in Asset Studio (control/CANCEL holds the task id or 'all'). Candidates already made are kept."""
        try: return (self.dir / "CANCEL").read_text().strip() in (str(tid), "all")
        except OSError: return False

    def clear_cancel(self):
        try: (self.dir / "CANCEL").unlink()
        except OSError: pass

    def sample(self):
        g = gpu_stats(); rf = ram_free_mb(); free_gb = shutil.disk_usage(self.cfg["workspace"]).free / 1e9
        real = {"gpu_temp_c": g.get("temp_c"), "vram_used_mib": g.get("vram_used_mib"), "free_ram_mb": rf, "free_disk_gb": round(free_gb, 1)}
        fk = fake_sensors(self.cfg["workspace"])
        eff = dict(real); eff.update({k: v for k, v in fk.items() if k in real}); eff["fake"] = sorted(fk) if fk else []
        return real, eff

    def output_gb(self):
        """Size of the workforce's own production folder (cached 60 s)."""
        if time.time() - getattr(self, "_og_t", 0) > 60:
            tot = 0
            for dp, dn, fn in os.walk(self.cfg["workspace"]):
                for f in fn:
                    try: tot += os.path.getsize(os.path.join(dp, f))
                    except OSError: pass
            self._og, self._og_t = tot / 1e9, time.time()
        fk = fake_sensors(self.cfg["workspace"]).get("output_gb")
        return fk if fk is not None else self._og

    def gate(self):
        """Blocks while paused or resources unsafe. Returns False if the worker should stop."""
        warned = set()
        while True:
            if self.stop_requested(): return False
            real, eff = self.sample(); lim = self.cfg["limits"]
            if time.time() - getattr(self, "_last_res", 0) > self.cfg.get("resource_log_s", 30):
                self._last_res = time.time()
                self.log("RES gpu_temp=%sC vram=%sMiB free_ram=%sMB free_disk=%sGB%s" % (real["gpu_temp_c"], real["vram_used_mib"], real["free_ram_mb"], real["free_disk_gb"], " (TEST sensor override active: %s)" % eff["fake"] if eff["fake"] else ""))
            reason = None
            if (self.dir / "PAUSE").exists(): reason = "paused by user"
            if (eff["gpu_temp_c"] or 0) >= lim["gpu_temp_pause_c"]: reason = "GPU temp %sC >= %sC" % (eff["gpu_temp_c"], lim["gpu_temp_pause_c"])
            if eff["free_ram_mb"] is not None and eff["free_ram_mb"] < lim["min_free_ram_mb"]: reason = "free RAM %s MB < %s" % (eff["free_ram_mb"], lim["min_free_ram_mb"])
            if eff["free_disk_gb"] < lim["min_free_disk_gb"]: reason = "free disk %s GB < %s" % (eff["free_disk_gb"], lim["min_free_disk_gb"])
            if (eff["vram_used_mib"] or 0) > lim.get("max_vram_mib", 10**9): reason = "VRAM %s MiB > %s" % (eff["vram_used_mib"], lim["max_vram_mib"])
            if lim.get("max_output_gb"):
                og = self.output_gb()
                if og is not None and og > lim["max_output_gb"]: reason = "production output %.1f GB > storage limit %s GB" % (og, lim["max_output_gb"])
            if not reason:
                if warned: self.log("RESUMED after pause condition cleared")
                return True
            if reason not in warned: self.log("PAUSED: " + reason); warned.add(reason)
            time.sleep(self.cfg.get("pause_poll_s", 5))


# ------------------------------------------------------------------ Blender
def run_blender(cfg, script, args, timeout, gui=False):
    """gui=True (Live Blender mode) opens a VISIBLE Blender window running the same trusted script; otherwise headless."""
    cmd = [cfg["blender_exe"]] + ([] if gui else ["--background"]) + ["--factory-startup", "--python", str(script), "--"] + [str(a) for a in args]
    flags = 0x08000000 if (os.name == "nt" and not gui) else 0
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, creationflags=flags)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out[-3000:]
    except subprocess.TimeoutExpired:
        p.kill(); return -9, "TIMEOUT after %ss" % timeout


# ------------------------------------------------------------------ prompts / schemas
ANALYSIS_SCHEMA = {"type": "object", "required": ["silhouette", "proportions", "materials", "colors_rgb", "distinctive_features", "structural_components"],
                   "properties": {"silhouette": {"type": "string"}, "proportions": {"type": "string"}, "materials": {"type": "array", "items": {"type": "string"}},
                                  "colors_rgb": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                                  "distinctive_features": {"type": "array", "items": {"type": "string"}}, "structural_components": {"type": "array", "items": {"type": "string"}},
                                  "surface_condition": {"type": "string"}, "relative_scale": {"type": "string"}}}


def family_schema():
    return {"type": "object", "required": ["family", "needs_higher_level", "reason"],
            "properties": {"family": {"type": "string", "enum": list(SCHEMA) + ["unsupported"]}, "needs_higher_level": {"type": "boolean"}, "reason": {"type": "string"}}}


def spec_schema(family):
    """Strict per-family schema: EVERY generator parameter is required, no extra keys."""
    keys = sorted(SCHEMA[family])
    color = {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}
    props = {k: {"type": "integer" if k in ("ribs", "cols", "rows") else "number"} for k in keys}
    props.update(color_a=color, color_b=color, seed={"type": "integer"})
    return {"type": "object", "required": ["params", "mandatory_features", "ambiguities", "conflicts"],
            "properties": {"params": {"type": "object", "required": keys + ["color_a", "color_b", "seed"], "properties": props, "additionalProperties": False},
                           "mandatory_features": {"type": "array", "items": {"type": "string"}}, "ambiguities": {"type": "array", "items": {"type": "string"}},
                           "conflicts": {"type": "array", "items": {"type": "string"}}}}


FAMILY_HELP = ("Generator families (units metres, Z up): "
               "machinery = pump/tank/motor-driven industrial equipment on a base plate: a housing cylinder + motor cylinder + ribs + an upward inlet pipe and a sideways outlet pipe, both flanged. "
               "modular_wall = framed wall panel module (cols x rows of panels with ribs, optional door opening, trim). "
               "Anything organic (creatures, characters), cloth, or not matching these => family 'unsupported' and needs_higher_level true. "
               "Allowed ranges: " + json.dumps({f: {k: list(v) for k, v in s.items()} for f, s in SCHEMA.items()}) +
               ". color_a is the main material colour and color_b the accent colour, each [r,g,b] 0..1. wear 0..1 = corrosion/damage. "
               "For machinery, overall width ~ max(base_w, 2*housing_radius+2*pipe_length), depth = base_l, height = base_h + housing/motor diameter + pipe_length.")


def plan_prompt(c, analysis):
    dims = c.get("dimensions_m")
    return ("You convert an APPROVED game-asset concept into numeric parameters for a trusted procedural generator. Do not redesign the asset. "
            "Never invent major creative features; list unclear points under ambiguities and conflicts between images and text under conflicts.\n" + FAMILY_HELP +
            "\n\nCONCEPT: %s (category %s)\nDESCRIPTION:\n%s\nREQUIRED DIMENSIONS (x width, y depth, z height, metres): %s\nMATERIALS/COLORS: %s\nPROHIBITED CHANGES: %s\nREFERENCE ANALYSIS: %s\n\n"
            "Return the JSON spec. Choose parameters so the finished model matches the required dimensions."
            % (c["name"], c["category"], c["_description"][:3000], json.dumps(dims), json.dumps(c.get("materials_colors")), json.dumps(c.get("prohibited_changes")), json.dumps(analysis)))


# ------------------------------------------------------------------ pipeline
STAGES = ["reading references", "searching existing assets", "selecting modeling method", "preparing geometry", "modifying mesh",
          "applying materials", "rigging", "rendering", "validating", "repairing", "awaiting review"]


def _words(*xs):
    out = []
    for x in xs:
        for w in str(x or "").lower().replace("-", " ").replace("_", " ").split():
            if len(w) > 2 and w not in ("the", "and", "with", "for", "industrial"): out.append(w)
    return out


class Worker:
    def __init__(self, cfg, llm=None, log=None):
        self.cfg = cfg; self.root = pathlib.Path(cfg["workspace"])
        for d in ("output", "logs", "supervisor", "control", "awaiting_review"): (self.root / d).mkdir(parents=True, exist_ok=True)
        self.logf = open(self.root / "logs" / "worker.log", "a", encoding="utf-8")
        self.log = log or self._log
        self.llm = llm or Ollama(cfg["ollama_url"])
        self.db = wfdb.DB(str(self.root / "tasks.db"))
        self.ctl = Control(cfg, self.log)
        pf = self.root / "control" / "worker.pid"
        if pf.exists():
            try:
                old = int(pf.read_text())
                if old != os.getpid() and pid_alive(old):
                    self.log("another worker (pid %d) is already running for this workspace; exiting" % old); sys.exit(3)
            except ValueError:
                pass
        pf.write_text(str(os.getpid()))
        self.last_supervisor = 0; self.last_persistent = time.time(); self.started = time.time(); self.tasks_done = 0

    def _log(self, m):
        line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), m); print(line, flush=True); self.logf.write(line + "\n"); self.logf.flush()

    def stage(self, tid, concept_id, name, **extra):
        """Live status for Asset Studio: control/status.json (atomic replace) + task history."""
        st = {"pid": os.getpid(), "started": self.started, "task_id": tid, "concept_id": concept_id, "stage": name, "since": time.time(),
              "view_mode": self.cfg.get("view_mode", "background"), "tasks_done": self.tasks_done, "max_hours": self.cfg["max_hours"]}
        st.update(extra)
        p = self.root / "control" / "status.json"; tmp = p.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(st), encoding="utf-8"); os.replace(tmp, p)
        except OSError:
            pass
        if tid: self.db.hist(tid, "stage", name)

    # -------- queue
    def scan(self):
        for rev_dir in concepts.discover(self.cfg["concepts_root"]):
            ok, reason, c = concepts.check_eligibility(rev_dir)
            if c is None: self.log("SKIP %s: %s" % (rev_dir, reason)); continue
            prio = c.get("priority", 5)
            tid = self.db.add(rev_dir, c["id"], c["revision"], c["_hash"], prio)
            if tid is None:
                row = [t for t in self.db.all() if t["rev_dir"] == rev_dir and t["content_hash"] == c["_hash"]][0]
                if ok and row["state"] == "blocked" and (row["error"] or "").startswith(("blocked:", "rejected:")): self.db.set(row["id"], "pending", error=None); self.log("task %d unblocked: %s" % (row["id"], reason))
                continue
            if not ok:
                self.db.set(tid, "blocked", error=reason); self.log("task %d BLOCKED %s r%s: %s" % (tid, c["id"], c["revision"], reason))

    def run(self, once=False):
        self.log("worker start pid=%d max_hours=%s view_mode=%s" % (os.getpid(), self.cfg["max_hours"], self.cfg.get("view_mode", "background")))
        n = self.db.recover(alive=pid_alive)
        if n: self.log("recovered %d interrupted task(s) -> pending" % n)
        if os.name == "nt":  # keep the PC from SLEEPING while this worker runs (screen may still turn off/lock); released when the worker exits
            try:
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
                self.log("sleep prevented while the worker runs (display may still turn off)")
            except Exception as e: self.log("could not request no-sleep: %r" % e)
        max_tasks = int(self.cfg.get("max_tasks_per_run") or 0)
        while True:
            self.stage(None, None, "idle")
            if not self.ctl.gate(): self.log("stop requested or time limit reached"); break
            if max_tasks and self.tasks_done >= max_tasks: self.log("task limit for this run reached (%d); stopping" % max_tasks); break
            self.scan()
            t = self.db.claim_next()
            if not t:
                self.supervisor_package(); self.log("queue empty")
                if once: break
                if self.cfg.get("exit_when_queue_empty"):
                    self.log("approved queue exhausted; stopping (no filler assets are generated)"); break
                time.sleep(self.cfg["idle_poll_s"]); continue
            try:
                self.process(t)
            except Exception as e:
                self.log("task %d crashed: %r" % (t["id"], e)); self.db.set(t["id"], "failed", error=traceback.format_exc()[-1500:])
            self.tasks_done += 1
            if time.time() - self.last_supervisor > self.cfg["supervisor_interval_min"] * 60 or once:
                self.supervisor_package()
        self.supervisor_package(persistent=True, reason="worker end"); self.stage(None, None, "stopped"); self.log("worker end")
        try: (self.root / "control" / "worker.pid").unlink()
        except OSError: pass

    # -------- helpers
    def gen_and_validate(self, ad, family, tag, params, expected, max_tris, tid, cid):
        """One trusted generation + clean-process validation. Returns a verdict dict with 'failures'."""
        ad.mkdir(parents=True, exist_ok=True); cfg = self.cfg
        json.dump({"family": family, "tag": tag, "params": params}, open(ad / "params.json", "w"), indent=1)
        gui = cfg.get("view_mode") == "live"
        self.stage(tid, cid, "preparing geometry", live_blender=gui)
        args = [ad / "params.json", ad] + (["--live", cfg.get("live_step_delay_s", 0.6)] if gui else [])
        t0 = time.time()
        rc, log = run_blender(cfg, HERE.parent / "blender" / "gen.py", args, cfg["blender_timeout_s"] + (120 if gui else 0), gui=gui)
        (ad / "blender_gen.log").write_text(log, encoding="utf-8", errors="replace")
        greport = ad / "gen_report.json"
        verdict = {"gen_rc": rc, "dir": str(ad)}
        if rc != 0 or not greport.exists() or not json.load(open(greport)).get("ok"):
            verdict["failures"] = ["generation failed rc=%s: %s" % (rc, log[-400:])]; verdict["seconds"] = round(time.time() - t0, 1); return verdict
        gr = json.load(open(greport)); verdict["generator"] = gr
        self.stage(tid, cid, "validating")
        fbx = ad / gr["fbx"] if gr.get("fbx") else None
        req = {"file": str(fbx or ""), "expected_dims": expected, "dim_tolerance": cfg["dim_tolerance"], "max_tris": max_tris, "require_materials": True}
        json.dump(req, open(ad / "validation_request.json", "w"))
        rc2, log2 = run_blender(cfg, HERE.parent / "blender" / "validate.py", [ad / "validation_request.json", ad / "validation.json"], cfg["blender_timeout_s"])
        if rc2 != 0 or not (ad / "validation.json").exists():
            verdict["failures"] = ["validation run failed rc=%s: %s" % (rc2, log2[-300:])]
        else:
            val = json.load(open(ad / "validation.json")); verdict["validation"] = val
            verdict["failures"] = ["%s: %s" % (x["name"], x["detail"]) for x in val["checks"] if not x["ok"]]
        verdict["seconds"] = round(time.time() - t0, 1)
        return verdict

    @staticmethod
    def cand_entry(name, rel, params, verdict):
        gr = verdict.get("generator") or {}; val = verdict.get("validation") or {}
        return {"name": name, "dir": rel, "params": params, "seed": (params or {}).get("seed"), "valid": not verdict.get("failures"),
                "failures": verdict.get("failures"), "dims_m": val.get("dims"), "tris": val.get("tris"), "previews": gr.get("previews", []),
                "fbx": gr.get("fbx"), "blend": gr.get("blend"), "glb": gr.get("glb"), "seconds": verdict.get("seconds")}

    def compare(self, c, render):
        if not c["_images"] or not render or not pathlib.Path(render).exists(): return None
        self.stage(None, c["id"], "reference comparison")
        try:
            return self.llm.chat_json(self.cfg["models"]["vision"], [{"role": "user", "content": "First image(s): approved concept art. Last image: a 3D render of the produced model. Rate how well the model matches the concept (score 1-5), list obviously missing features, silhouette/proportion/material mismatches. This is a preliminary automated opinion."}],
                                      {"type": "object", "required": ["score", "missing_features", "mismatches"], "properties": {"score": {"type": "integer"}, "missing_features": {"type": "array", "items": {"type": "string"}}, "mismatches": {"type": "array", "items": {"type": "string"}}}},
                                      images=c["_images"][:2] + [str(render)])
        except Exception as e:
            return {"error": repr(e)[:300]}

    def variant_params(self, family, base, v, expected, autofit):
        """Permitted variation only: seed, wear and slight colour change. Shape parameters and dimensions are kept."""
        rnd = _random.Random("%s-%s" % (base.get("seed"), v))
        q = dict(base); q["seed"] = int(base.get("seed") or 0) + 7919 * v
        q["wear"] = round(min(1.0, max(0.0, base.get("wear", 0.3) + rnd.uniform(-0.2, 0.2))), 3)
        for k in ("color_a", "color_b"):
            if k in q: q[k] = [round(min(1, max(0, x + rnd.uniform(-0.06, 0.06))), 3) for x in q[k]]
        clean, errs = validate_params(family, q)
        return (autofit(clean) if not errs else None), errs

    # -------- one task
    def process(self, t):
        kind = t.get("kind") or "produce"
        if kind == "refine": return comfy_worker.process_refine(self, t)
        if kind in ("correction", "regenerate"): return self.process_followup(t)
        return self.process_produce(t)

    def process_produce(self, t):
        tid = t["id"]; t_start = time.time(); self.db.set(tid, "running", attempts=t["attempts"] + 1)
        ok, reason, c = concepts.check_eligibility(t["rev_dir"])  # re-verify at execution time
        if not ok:
            self.db.set(tid, "blocked", error=reason); self.log("task %d blocked at run time: %s" % (tid, reason)); return
        if c["_hash"] != t["content_hash"]:
            self.db.set(tid, "blocked", error="concept changed after queueing (outdated task)"); return
        out = self.root / "output" / c["id"] / ("rev-%03d" % c["revision"]); out.mkdir(parents=True, exist_ok=True)
        self.db.set(tid, outdir=str(out))
        self.log("task %d: %s r%s (%s)" % (tid, c["id"], c["revision"], reason))
        cfg, llm = self.cfg, self.llm
        import equipment_stage
        if equipment_stage.handles(c):
            return equipment_stage.produce(self, t, c, out, reason, t_start)   # deterministic category route: tools/mechanical/infrastructure/environments bypass creature rigging + image-to-3D
        models = cfg["models"]; cid = c["id"]
        n_var = max(1, min(int(c.get("candidate_variants") or cfg.get("candidate_variants", 3)), 6))
        dims = c.get("dimensions_m") or {}
        expected = [dims.get("x"), dims.get("y"), dims.get("z")] if dims else None
        if expected and None in expected: expected = None
        max_tris = c.get("max_triangles", cfg["max_triangles"])
        engine = c.get("engine") or cfg.get("engine", "auto")  # auto | modify | parametric | comfy_i2m | comfy_mv | hybrid
        if engine in ("comfy_i2m", "hybrid") and comfy_worker.comfy_available(cfg, c):
            json.dump({"engine": engine, "selected_by": "owner/config setting", "why": "engine set to %s" % engine}, open(out / "engine_decision.json", "w"), indent=1)
            return comfy_worker.process_comfy(self, t, c, out, reason, t_start, expected, max_tris, min(n_var, int((cfg.get("comfyui") or {}).get("candidates", 2))))
        if engine == "comfy_mv": self.db.set(tid, "blocked", error="comfy_mv (multi-view) is not implemented yet"); return
        # 1 interpret references
        analysis = {}
        if c["_images"]:
            if not self.ctl.gate(): self.db.set(tid, "pending"); return
            self.stage(tid, cid, "reading references")
            try:
                analysis = llm.chat_json(models["vision"], [{"role": "user", "content": "Describe this game concept art for a 3D modeller: silhouette, proportions, materials, dominant colours as RGB 0..1, distinctive features, structural components, surface condition and relative scale. Only what is visible."}],
                                         ANALYSIS_SCHEMA, images=c["_images"][:cfg["max_reference_images"]])
            except Exception as e:
                analysis = {"error": repr(e)[:300]}; self.log("task %d reference analysis failed: %r" % (tid, e))
        json.dump(analysis, open(out / "reference_analysis.json", "w"), indent=1)
        # 1b existing free assets first (Method A), confirmed by the model as the SAME kind of object
        if expected and cfg.get("library_root") and c.get("allow_library", True) and (pathlib.Path(cfg["library_root"]) / "registry.json").exists():
            if not self.ctl.gate(): self.db.set(tid, "pending"); return
            done = self.try_library(t, c, out, expected, max_tris, n_var, analysis, reason, t_start)
            if done: return
        # 2-3 plan + validate spec (spec errors are fed back; counts toward repairs)
        self.stage(tid, cid, "selecting modeling method")
        msgs = [{"role": "user", "content": plan_prompt(c, analysis)}]
        spec, clean, errs = None, None, ["no spec"]
        max_rep = cfg["max_repair_attempts"]
        if not self.ctl.gate(): self.db.set(tid, "pending"); return
        try:
            fam = llm.chat_json(models["planner"], msgs[:1] + [{"role": "user", "content": "First decide ONLY which generator family fits this concept (or 'unsupported' / needs_higher_level for organic creatures, characters, or anything the families cannot represent faithfully)."}], family_schema())
        except Exception as e:
            self.db.set(tid, "failed", error="family decision failed: %r" % e); return
        family = fam.get("family")
        if (fam.get("needs_higher_level") or family not in SCHEMA) and engine in ("auto",) and comfy_worker.comfy_available(cfg, c) \
                and comfy_worker.category_class(c) != "architecture":  # strict modular dimensions: never image-to-3D by default
            why = "parametric families cannot represent this concept (%s); class %s; reference image available -> ComfyUI image-to-3D" % (str(fam.get("reason") or family)[:200], comfy_worker.category_class(c))
            json.dump({"engine": "comfy_i2m", "selected_by": "auto router", "why": why}, open(out / "engine_decision.json", "w"), indent=1)
            self.log("task %d: %s" % (tid, why))
            return comfy_worker.process_comfy(self, t, c, out, reason, t_start, expected, max_tris, min(n_var, int((cfg.get("comfyui") or {}).get("candidates", 2))))
        if fam.get("needs_higher_level") or family not in SCHEMA:
            self.db.set(tid, "blocked", error="beyond current worker capabilities: " + str(fam.get("reason") or family))
            self.log("task %d flagged for higher-level modelling help" % tid); return
        for attempt in range(max_rep + 1):
            if not self.ctl.gate(): self.db.set(tid, "pending"); return
            self.db.set(tid, "repairing" if attempt else "running", repair_attempts=attempt)
            try:
                spec = llm.chat_json(models["planner"], msgs, spec_schema(family)); spec["family"] = family
            except Exception as e:
                errs = ["planner failed: %r" % e]; continue
            json.dump(spec, open(out / ("spec_attempt%d.json" % attempt), "w"), indent=1)
            self.stage(tid, cid, "selecting modeling method", spec_file=str(out / ("spec_attempt%d.json" % attempt)))
            if spec.get("conflicts"):
                self.log("task %d image/description conflicts flagged: %s" % (tid, spec["conflicts"]))
            clean, errs = validate_params(family, spec["params"])
            if not errs: break
            msgs = msgs + [{"role": "assistant", "content": json.dumps(spec)}, {"role": "user", "content": "The spec is invalid: " + "; ".join(errs) + ". Return a corrected full JSON spec."}]
        if errs:
            self.db.set(tid, "failed", error="spec invalid after repairs: %s" % errs); return
        autofit_log = []
        def autofit(q):
            if not expected: return q
            pd = predict_dims(family, q); e = max(abs(pd[i] - expected[i]) / max(expected[i], 1e-6) for i in range(3))
            if e <= cfg["dim_tolerance"] * 0.3: return q
            q2, pd2, ch = fit_params(family, q, expected)
            autofit_log.append({"before": pd, "after": pd2, "changed": {k: [q[k], q2[k]] for k in ch}})
            self.log("task %d deterministic dimension fit: predicted %s -> %s (changed %s)" % (tid, [round(x, 3) for x in pd], [round(x, 3) for x in pd2], ch))
            return q2
        clean = autofit(clean)
        # 4-8 generate, validate, repair
        evidence = []
        tag = (c["id"].replace("-", "_") + "_r%03d" % c["revision"])
        for attempt in range(max_rep + 1):
            if not self.ctl.gate(): self.db.set(tid, "pending"); return
            self.db.set(tid, "running")
            verdict = self.gen_and_validate(out / ("attempt-%d" % attempt), family, tag, clean, expected, max_tris, tid, cid)
            verdict["attempt"] = attempt; verdict["params"] = clean
            fails = verdict["failures"]; evidence.append(verdict)
            if not fails: break
            self.log("task %d attempt %d failed: %s" % (tid, attempt, fails))
            if attempt >= max_rep: break
            self.db.set(tid, "repairing", repair_attempts=attempt + 1); self.stage(tid, cid, "repairing", attempt=attempt + 1, failures=fails[:5])
            meas = (verdict.get("validation") or {}).get("dims")
            hint = ""
            if meas and expected:
                hint = " Per-axis (x width, y depth, z height): measured %s, required %s -> change factor %s." % (meas, expected, [round(expected[i] / meas[i], 2) if meas[i] else None for i in range(3)])
            prev = clean
            for k, temp in enumerate((0.2, 0.8)):
                msgs = [{"role": "user", "content": plan_prompt(c, analysis)}, {"role": "assistant", "content": json.dumps({"params": prev, "mandatory_features": spec.get("mandatory_features", []), "ambiguities": [], "conflicts": []})},
                        {"role": "user", "content": "Technical validation of these parameters FAILED: " + "; ".join(fails) + "." + hint + " Change the numeric parameters that determine the failing dimensions (e.g. radii, lengths, base size, pipe length) proportionally so the model meets the required size, keeping the approved design. Returning identical numbers is not acceptable. Return the full corrected JSON."}]
                try:
                    spec2 = llm.chat_json(models["planner"], msgs, spec_schema(family), temperature=temp)
                    c2, e2 = validate_params(family, spec2.get("params", {}))
                    if e2: self.log("task %d repair proposal invalid: %s" % (tid, e2)); continue
                    if c2 == clean: self.log("task %d repair proposal identical, retrying hotter" % tid); continue
                    clean = autofit(c2); break
                except Exception as e:
                    self.log("task %d repair call failed: %r" % (tid, e))
        final = evidence[-1]
        json.dump(evidence, open(out / "production_history.json", "w"), indent=1)
        if final["failures"]:
            self.db.set(tid, "failed", error="; ".join(final["failures"])[:1500], result={"evidence": str(out / "production_history.json")})
            self.log("task %d FAILED after %d attempts; evidence kept" % (tid, len(evidence))); return
        adir = pathlib.Path(final["dir"])
        dest = self.root / "awaiting_review" / ("%s_r%03d" % (c["id"], c["revision"]))
        if dest.exists(): shutil.rmtree(dest)
        shutil.copytree(adir, dest)
        cands = [self.cand_entry("candidate_1", ".", clean, final)]
        # 8b permitted variations (seed / wear / slight colour), same shape and dimensions
        for v in range(2, n_var + 1):
            if not self.ctl.gate(): break
            vp, verr = self.variant_params(family, clean, v, expected, autofit)
            if vp is None: self.log("task %d variant %d params invalid: %s" % (tid, v, verr)); continue
            self.stage(tid, cid, "preparing geometry", variant=v, of=n_var)
            vd = out / ("variant-%d" % v)
            vv = self.gen_and_validate(vd, family, "%s_v%d" % (tag, v), vp, expected, max_tris, tid, cid)
            if not vv["failures"]:
                shutil.copytree(vd, dest / ("candidate_%d" % v), dirs_exist_ok=True)
            cands.append(self.cand_entry("candidate_%d" % v, "candidate_%d" % v if not vv["failures"] else str(vd), vp, vv))
            self.log("task %d variant %d: %s" % (tid, v, "valid" if not vv["failures"] else vv["failures"][:2]))
        self.stage(tid, cid, "rendering", note="reference comparison")
        comparison = self.compare(c, adir / final["generator"]["previews"][0])
        record = {"concept_id": c["id"], "name": c.get("name"), "revision": c["revision"], "content_hash": c["_hash"], "approval": reason,
                  "disposable": c.get("disposable_test") is True, "method": "C", "family": family,
                  "seed": clean.get("seed"), "params": clean, "mandatory_features": spec.get("mandatory_features"), "ambiguities": spec.get("ambiguities"),
                  "conflicts": spec.get("conflicts"), "reference_comparison": comparison, "attempts": len(evidence),
                  "repair_history": [{"attempt": e["attempt"], "failures": e["failures"], "seconds": e.get("seconds")} for e in evidence],
                  "production_seconds": round(time.time() - t_start, 1), "candidates": cands,
                  "rigging": "none: static mesh (the parametric generators do not rig)",
                  "provenance": {"method": "trusted procedural generator gen.py (family %s)" % family, "third_party_assets": [], "license": "original procedural output"},
                  "dimension_autofit": autofit_log, "validation": final.get("validation"), "files": sorted(p.name for p in dest.iterdir()), "models": cfg["models"],
                  "reference_images": c["_images"], "rev_dir": t["rev_dir"],
                  "note": "Automated visual judgments are preliminary. Awaiting supervisor/owner review; NOT accepted for Unity."}
        json.dump(record, open(dest / "asset_record.json", "w"), indent=1)
        self.db.set(tid, "awaiting_review", result={"dir": str(dest)}, error=None)
        self.stage(tid, cid, "awaiting review", dir=str(dest))
        self.log("task %d -> awaiting_review (%s, %d candidate(s), %d valid)" % (tid, dest, len(cands), sum(1 for x in cands if x["valid"])))

    def try_library(self, t, c, out, expected, max_tris, n_var, analysis, reason, t_start):
        """Method A: modify a commercially-usable library asset. Returns True if the task was completed (awaiting review)."""
        tid, cid, cfg = t["id"], c["id"], self.cfg
        lib = pathlib.Path(cfg["library_root"])
        self.stage(tid, cid, "searching existing assets")
        tags = c.get("library_tags") or _words(c.get("name"), c.get("category"))
        req = {"id": cid, "revision": c["revision"], "query_tags": tags, "target_dims": expected, "max_triangles": max_tris, "style": c.get("library_style") or {}}
        d = hybrid.route(lib, req)
        decision = {"route": d, "request": req}
        if d["method"] != "A":
            decision["result"] = "no library match; parametric/other route"; json.dump(decision, open(out / "method_decision.json", "w"), indent=1); return False
        a = json.loads((lib / "registry.json").read_text())["assets"][d["asset"]]
        self.stage(tid, cid, "selecting modeling method", candidate_asset=d["asset"])
        try:
            conf = self.llm.chat_json(cfg["models"]["planner"], [{"role": "user", "content":
                "Concept to build: %s (category %s). Description: %s\nReference analysis: %s\n\nCandidate free library asset: name '%s', tags %s, size %s m.\n"
                "Is this asset the SAME kind of object, so that rescaling/retinting it would faithfully produce the concept? Answer suitable=false if it is a different object, "
                "even a similar-looking one. The approved concept is the design authority." % (c["name"], c["category"], c["_description"][:1500], json.dumps(analysis)[:1500],
                a.get("name"), a.get("tags"), a.get("dimensions_m"))}],
                {"type": "object", "required": ["suitable", "reason"], "properties": {"suitable": {"type": "boolean"}, "reason": {"type": "string"}}})
        except Exception as e:
            conf = {"suitable": False, "reason": "confirmation failed: %r" % e}
        decision["model_confirmation"] = conf
        if not conf.get("suitable"):
            decision["result"] = "library candidate rejected by the model as a different object"; json.dump(decision, open(out / "method_decision.json", "w"), indent=1)
            self.log("task %d library candidate %s rejected: %s" % (tid, d["asset"], conf.get("reason"))); return False
        self.stage(tid, cid, "modifying mesh", source_asset=d["asset"])
        res = hybrid.method_a(lib, cfg["blender_exe"], req, d["asset"], out / "methodA", n_var)
        decision["candidates"] = res; json.dump(decision, open(out / "method_decision.json", "w"), indent=1)
        valid = [r for r in res if r["validation_ok"]]
        if not valid:
            self.log("task %d Method A produced no valid candidate; falling back to the parametric route" % tid); return False
        dest = self.root / "awaiting_review" / ("%s_r%03d" % (cid, c["revision"]))
        if dest.exists(): shutil.rmtree(dest)
        dest.mkdir(parents=True)
        cands = []
        for r in res:
            src = out / "methodA" / ("candidate_%d" % r["candidate"]); name = "candidate_%d" % r["candidate"]
            if r["validation_ok"]: shutil.copytree(src, dest / name)
            rep = r.get("report") or {}; val = {}
            try: val = json.loads((src / "validation.json").read_text())
            except Exception: pass
            stem = "%s_c%d" % (cid, r["candidate"])
            cands.append({"name": name, "dir": name if r["validation_ok"] else str(src), "valid": r["validation_ok"], "failures": r["failed_checks"],
                          "dims_m": val.get("dims") or rep.get("dims_m"), "tris": val.get("tris") or rep.get("triangles"), "previews": [p for p in rep.get("previews", []) if p.endswith(".png")],
                          "fbx": stem + ".fbx", "blend": stem + ".blend", "glb": stem + ".glb", "seconds": r["seconds"], "provenance": "provenance.json"})
        first = dest / cands[0]["dir"] if cands[0]["valid"] else None
        prev = None
        for cd in cands:
            if cd["valid"] and cd["previews"]: prev = dest / cd["dir"] / cd["previews"][0]; break
        self.stage(tid, cid, "rendering", note="reference comparison")
        comparison = self.compare(c, prev)
        record = {"concept_id": cid, "name": c.get("name"), "revision": c["revision"], "content_hash": c["_hash"], "approval": reason,
                  "disposable": c.get("disposable_test") is True, "method": "A", "family": None, "source_asset": d["asset"],
                  "source_license": a["license"], "source_url": a.get("url"), "source_creator": a.get("creator"),
                  "reference_comparison": comparison, "candidates": cands, "production_seconds": round(time.time() - t_start, 1),
                  "repair_history": [], "rigging": "rig kept from source" if a.get("has_armature") else "none: static mesh",
                  "method_decision": {"why": d["why"], "detail": d.get("detail"), "model_confirmation": conf},
                  "provenance": {"method": "A: structured modification of a CC0 library asset (modify.py)", "third_party_assets": [d["asset"]], "license": a["license"].get("spdx")},
                  "reference_images": c["_images"], "rev_dir": t["rev_dir"],
                  "note": "Automated visual judgments are preliminary. Awaiting supervisor/owner review; NOT accepted for Unity."}
        json.dump(record, open(dest / "asset_record.json", "w"), indent=1)
        self.db.set(tid, "awaiting_review", result={"dir": str(dest)}, error=None)
        self.stage(tid, cid, "awaiting review", dir=str(dest))
        self.log("task %d -> awaiting_review via Method A (%s), %d/%d valid" % (tid, d["asset"], len(valid), len(res))); return True

    def process_followup(self, t):
        """Owner-requested correction or regeneration of an existing candidate. Permitted changes only; creative changes need a new revision."""
        tid = t["id"]; t_start = time.time(); self.db.set(tid, "running", attempts=t["attempts"] + 1)
        p = json.loads(t["payload"] or "{}"); item = pathlib.Path(p.get("item_dir", ""))
        try:
            rec = json.loads((item / "asset_record.json").read_text(encoding="utf-8"))
        except Exception as e:
            self.db.set(tid, "failed", error="cannot read asset record: %r" % e); return
        ok, reason, c = concepts.check_eligibility(t["rev_dir"])
        if not ok: self.db.set(tid, "blocked", error=reason); return
        if c["_hash"] != rec.get("content_hash"):
            self.db.set(tid, "blocked", error="concept changed since this candidate was produced; corrections need the current approved revision"); return
        if rec.get("method") != "C" or rec.get("family") not in SCHEMA:
            self.db.set(tid, "blocked", error="corrections are only supported for parametric (method C) candidates in this build; request a new concept revision instead"); return
        cid = c["id"]; family = rec["family"]
        base = next((x for x in rec.get("candidates", []) if x["name"] == p.get("candidate")), None) or {"params": rec["params"]}
        dims = c.get("dimensions_m") or {}
        expected = [dims.get("x"), dims.get("y"), dims.get("z")] if dims and None not in (dims.get("x"), dims.get("y"), dims.get("z")) else None
        def autofit(q):
            if not expected: return q
            return fit_params(family, q, expected)[0]
        if t.get("kind") == "regenerate":
            self.stage(tid, cid, "preparing geometry", note="regenerating approved variation")
            newp, errs = self.variant_params(family, base["params"], 100 + tid, expected, autofit)
            note = {"kind": "regenerate", "from": p.get("candidate")}
        else:
            self.stage(tid, cid, "selecting modeling method", note="translating owner feedback")
            fb = p.get("feedback", "")[:1000]
            sch = spec_schema(family); sch = {"type": "object", "required": ["permitted", "reason", "params"],
                                              "properties": {"permitted": {"type": "boolean"}, "reason": {"type": "string"}, "params": sch["properties"]["params"]}}
            try:
                r = self.llm.chat_json(self.cfg["models"]["planner"], [{"role": "user", "content": FAMILY_HELP + "\n\nAPPROVED CONCEPT: %s\nREQUIRED DIMENSIONS: %s\nCURRENT PARAMETERS: %s\n\nOWNER FEEDBACK: %s\n\n"
                    "Translate the feedback into changed parameter values. permitted=true ONLY if it adjusts existing parameters within the approved design "
                    "(proportions within the required overall dimensions, wear, colour, rib/panel counts, pipe sizes). If it adds new components, changes what the object is, "
                    "or needs different overall dimensions, set permitted=false (a new approved concept revision is required) and return the current parameters unchanged."
                    % (c["name"], json.dumps(expected), json.dumps(base["params"]), fb)}], sch)
            except Exception as e:
                self.db.set(tid, "failed", error="feedback translation failed: %r" % e); return
            if not r.get("permitted"):
                self.db.set(tid, "blocked", error="needs a new approved concept revision: " + str(r.get("reason"))[:400]); return
            newp, errs = validate_params(family, r["params"])
            newp = autofit(newp) if not errs else None
            note = {"kind": "correction", "from": p.get("candidate"), "feedback": fb, "model_reason": r.get("reason")}
        if newp is None: self.db.set(tid, "failed", error="invalid parameters: %s" % errs); return
        cd = item / "corrections" / ("task-%d" % tid)
        tag = "%s_r%03d_t%d" % (cid.replace("-", "_"), c["revision"], tid)
        v = self.gen_and_validate(cd, family, tag, newp, expected, c.get("max_triangles", self.cfg["max_triangles"]), tid, cid)
        e = self.cand_entry("correction_t%d" % tid, "corrections/task-%d" % tid, newp, v); e.update(note)
        rec.setdefault("candidates", []).append(e); rec.setdefault("corrections", []).append({"task": tid, **note, "valid": e["valid"], "seconds": round(time.time() - t_start, 1)})
        json.dump(rec, open(item / "asset_record.json", "w"), indent=1)
        if v["failures"]:
            self.db.set(tid, "failed", error="; ".join(v["failures"])[:1500]); return
        self.db.set(tid, "awaiting_review", result={"dir": str(item), "candidate": e["name"]}, error=None)
        self.stage(tid, cid, "awaiting review", dir=str(item)); self.log("task %d correction -> %s" % (tid, cd))

    # -------- supervisor package
    def supervisor_package(self, persistent=None, reason="interval"):
        self.last_supervisor = time.time()
        if persistent is None:
            persistent = time.time() - self.last_persistent >= self.cfg["supervisor_interval_min"] * 60
        if persistent: self.last_persistent = time.time()
        g = gpu_stats()
        try:
            supervisor.write_package(self.root, self.db, persistent, {"gpu": g, "free_ram_mb": ram_free_mb()}, reason)
        except Exception as e:
            self.log("supervisor package failed: %r" % e)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", default=str(HERE.parent / "config.json")); ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    cfg = json.load(open(a.config))
    # test/ops overrides (never loosen safety: only shorten limits or point at the local Ollama)
    for env, key, cast in (("WF_MAX_HOURS", "max_hours", float), ("WF_BLENDER_TIMEOUT_S", "blender_timeout_s", float), ("WF_OLLAMA_URL", "ollama_url", str)):
        if os.environ.get(env):
            cfg[key] = cast(os.environ[env])
    Worker(cfg).run(once=a.once)


if __name__ == "__main__":
    main()
