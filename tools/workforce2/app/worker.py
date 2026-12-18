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
import concepts, wfdb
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

    def sample(self):
        g = gpu_stats(); rf = ram_free_mb(); free_gb = shutil.disk_usage(self.cfg["workspace"]).free / 1e9
        real = {"gpu_temp_c": g.get("temp_c"), "vram_used_mib": g.get("vram_used_mib"), "free_ram_mb": rf, "free_disk_gb": round(free_gb, 1)}
        fk = fake_sensors(self.cfg["workspace"])
        eff = dict(real); eff.update({k: v for k, v in fk.items() if k in real}); eff["fake"] = sorted(fk) if fk else []
        return real, eff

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
            if not reason:
                if warned: self.log("RESUMED after pause condition cleared")
                return True
            if reason not in warned: self.log("PAUSED: " + reason); warned.add(reason)
            time.sleep(self.cfg.get("pause_poll_s", 5))


# ------------------------------------------------------------------ Blender
def run_blender(cfg, script, args, timeout):
    cmd = [cfg["blender_exe"], "--background", "--factory-startup", "--python", str(script), "--"] + [str(a) for a in args]
    flags = 0x08000000 if os.name == "nt" else 0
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
        self.last_supervisor = 0

    def _log(self, m):
        line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), m); print(line, flush=True); self.logf.write(line + "\n"); self.logf.flush()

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
        self.log("worker start pid=%d max_hours=%s" % (os.getpid(), self.cfg["max_hours"]))
        n = self.db.recover()
        if n: self.log("recovered %d interrupted task(s) -> pending" % n)
        while True:
            if not self.ctl.gate(): self.log("stop requested or time limit reached"); break
            self.scan()
            t = self.db.next_pending()
            if not t:
                self.supervisor_package(); self.log("queue empty")
                if once: break
                time.sleep(self.cfg["idle_poll_s"]); continue
            try:
                self.process(t)
            except Exception as e:
                self.log("task %d crashed: %r" % (t["id"], e)); self.db.set(t["id"], "failed", error=traceback.format_exc()[-1500:])
            if time.time() - self.last_supervisor > self.cfg["supervisor_interval_min"] * 60 or once:
                self.supervisor_package()
        self.supervisor_package(); self.log("worker end")
        try: (self.root / "control" / "worker.pid").unlink()
        except OSError: pass

    # -------- one task
    def process(self, t):
        tid = t["id"]; self.db.set(tid, "running", attempts=t["attempts"] + 1)
        ok, reason, c = concepts.check_eligibility(t["rev_dir"])  # re-verify at execution time
        if not ok:
            self.db.set(tid, "blocked", error=reason); self.log("task %d blocked at run time: %s" % (tid, reason)); return
        if c["_hash"] != t["content_hash"]:
            self.db.set(tid, "blocked", error="concept changed after queueing (outdated task)"); return
        out = self.root / "output" / c["id"] / ("rev-%03d" % c["revision"]); out.mkdir(parents=True, exist_ok=True)
        self.db.set(tid, outdir=str(out))
        self.log("task %d: %s r%s (%s)" % (tid, c["id"], c["revision"], reason))
        cfg, llm = self.cfg, self.llm
        models = cfg["models"]
        # 1 interpret references
        analysis = {}
        if c["_images"]:
            if not self.ctl.gate(): self.db.set(tid, "pending"); return
            try:
                analysis = llm.chat_json(models["vision"], [{"role": "user", "content": "Describe this game concept art for a 3D modeller: silhouette, proportions, materials, dominant colours as RGB 0..1, distinctive features, structural components, surface condition and relative scale. Only what is visible."}],
                                         ANALYSIS_SCHEMA, images=c["_images"][:cfg["max_reference_images"]])
            except Exception as e:
                analysis = {"error": repr(e)[:300]}; self.log("task %d reference analysis failed: %r" % (tid, e))
        json.dump(analysis, open(out / "reference_analysis.json", "w"), indent=1)
        # 2-3 plan + validate spec (spec errors are fed back; counts toward repairs)
        msgs = [{"role": "user", "content": plan_prompt(c, analysis)}]
        spec, clean, errs = None, None, ["no spec"]
        max_rep = cfg["max_repair_attempts"]
        if not self.ctl.gate(): self.db.set(tid, "pending"); return
        try:
            fam = llm.chat_json(models["planner"], msgs[:1] + [{"role": "user", "content": "First decide ONLY which generator family fits this concept (or 'unsupported' / needs_higher_level for organic creatures, characters, or anything the families cannot represent faithfully)."}], family_schema())
        except Exception as e:
            self.db.set(tid, "failed", error="family decision failed: %r" % e); return
        family = fam.get("family")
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
            if spec.get("conflicts"):
                self.log("task %d image/description conflicts flagged: %s" % (tid, spec["conflicts"]))
            clean, errs = validate_params(family, spec["params"])
            if not errs: break
            msgs = msgs + [{"role": "assistant", "content": json.dumps(spec)}, {"role": "user", "content": "The spec is invalid: " + "; ".join(errs) + ". Return a corrected full JSON spec."}]
        if errs:
            self.db.set(tid, "failed", error="spec invalid after repairs: %s" % errs); return
        dims = c.get("dimensions_m") or {}
        expected = [dims.get("x"), dims.get("y"), dims.get("z")] if dims else None
        if expected and None in expected: expected = None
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
        for attempt in range(max_rep + 1):
            if not self.ctl.gate(): self.db.set(tid, "pending"); return
            ad = out / ("attempt-%d" % attempt); ad.mkdir(exist_ok=True)
            tag = (c["id"].replace("-", "_") + "_r%03d" % c["revision"])
            json.dump({"family": family, "tag": tag, "params": clean}, open(ad / "params.json", "w"), indent=1)
            self.db.set(tid, "running")
            rc, log = run_blender(cfg, HERE.parent / "blender" / "gen.py", [ad / "params.json", ad], cfg["blender_timeout_s"])
            (ad / "blender_gen.log").write_text(log, encoding="utf-8", errors="replace")
            greport = ad / "gen_report.json"
            verdict = {"attempt": attempt, "gen_rc": rc}
            if rc != 0 or not greport.exists() or not json.load(open(greport)).get("ok"):
                verdict["failure"] = "generation failed rc=%s: %s" % (rc, log[-400:]); fails = [verdict["failure"]]
            else:
                self.db.set(tid, "validating")
                gr = json.load(open(greport)); fbx = ad / gr["fbx"] if gr.get("fbx") else None
                req = {"file": str(fbx or ""), "expected_dims": expected, "dim_tolerance": cfg["dim_tolerance"], "max_tris": c.get("max_triangles", cfg["max_triangles"]), "require_materials": True}
                json.dump(req, open(ad / "validation_request.json", "w"))
                rc2, log2 = run_blender(cfg, HERE.parent / "blender" / "validate.py", [ad / "validation_request.json", ad / "validation.json"], cfg["blender_timeout_s"])
                if rc2 != 0 or not (ad / "validation.json").exists():
                    fails = ["validation run failed rc=%s: %s" % (rc2, log2[-300:])]
                else:
                    val = json.load(open(ad / "validation.json")); verdict["validation"] = val
                    fails = ["%s: %s" % (x["name"], x["detail"]) for x in val["checks"] if not x["ok"]]
                verdict["generator"] = gr
            verdict["failures"] = fails; evidence.append(verdict)
            if not fails: break
            self.log("task %d attempt %d failed: %s" % (tid, attempt, fails))
            if attempt >= max_rep: break
            self.db.set(tid, "repairing", repair_attempts=attempt + 1)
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
        # 9 reference comparison (preliminary)
        comparison = None
        if c["_images"]:
            prev = out / ("attempt-%d" % (len(evidence) - 1)) / final["generator"]["previews"][0]
            try:
                comparison = llm.chat_json(models["vision"], [{"role": "user", "content": "First image(s): approved concept art. Last image: a procedural 3D render of the produced model. Rate how well the model matches the concept (score 1-5), list obviously missing features, silhouette/proportion/material mismatches. This is a preliminary automated opinion."}],
                                           {"type": "object", "required": ["score", "missing_features", "mismatches"], "properties": {"score": {"type": "integer"}, "missing_features": {"type": "array", "items": {"type": "string"}}, "mismatches": {"type": "array", "items": {"type": "string"}}}},
                                           images=c["_images"][:2] + [str(prev)])
            except Exception as e:
                comparison = {"error": repr(e)[:300]}
        # 10 record + queue for supervisor
        adir = out / ("attempt-%d" % (len(evidence) - 1))
        dest = self.root / "awaiting_review" / ("%s_r%03d" % (c["id"], c["revision"]))
        if dest.exists(): shutil.rmtree(dest)
        shutil.copytree(adir, dest)
        record = {"concept_id": c["id"], "revision": c["revision"], "content_hash": c["_hash"], "approval": reason, "family": family,
                  "seed": clean.get("seed"), "params": clean, "mandatory_features": spec.get("mandatory_features"), "ambiguities": spec.get("ambiguities"),
                  "conflicts": spec.get("conflicts"), "reference_comparison": comparison, "attempts": len(evidence),
                  "provenance": {"method": "trusted procedural generator gen.py (family %s)" % family, "third_party_assets": [], "license": "original procedural output"},
                  "dimension_autofit": autofit_log, "validation": final.get("validation"), "files": sorted(p.name for p in dest.iterdir()), "models": models,
                  "note": "Automated visual judgments are preliminary. Awaiting supervisor review; NOT accepted for Unity."}
        json.dump(record, open(dest / "asset_record.json", "w"), indent=1)
        self.db.set(tid, "awaiting_review", result={"dir": str(dest)}, error=None)
        self.log("task %d -> awaiting_review (%s)" % (tid, dest))

    # -------- supervisor package
    def supervisor_package(self):
        self.last_supervisor = time.time()
        d = self.root / "supervisor" / "latest"; d.mkdir(parents=True, exist_ok=True)
        rows = self.db.all(); g = gpu_stats()
        lines = ["# Supervisor package (%s)" % time.strftime("%Y-%m-%d %H:%M:%S"), "", "Counts: %s" % json.dumps(self.db.counts()),
                 "GPU: %s  RAM free MB: %s" % (json.dumps(g), ram_free_mb()), "", "| task | concept | rev | state | repairs | error/result |", "|---|---|---|---|---|---|"]
        for r in rows:
            lines.append("| %d | %s | %s | %s | %s | %s |" % (r["id"], r["concept_id"], r["revision"], r["state"], r["repair_attempts"], (r["error"] or r["result"] or "")[:160].replace("|", "/")))
        lines += ["", "Review items (state=awaiting_review) are in `awaiting_review/<ID>_rNNN/` with previews, asset_record.json, validation.json.",
                  "Supervisor actions: accept (leave) / request changes (edit concept -> new revision) / adjust config. Recurring failures: see logs/worker.log."]
        (d / "summary.md").write_text("\n".join(lines), encoding="utf-8")
        json.dump(rows, open(d / "tasks.json", "w"), indent=1)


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
