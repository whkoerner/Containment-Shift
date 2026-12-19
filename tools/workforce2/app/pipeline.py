"""Unified staged production engine (v1). One engine for every entry point: Studio API, CLI (`python pipeline.py submit --brief text.txt [--image a.png ...]`, `run <job_dir>`), tests.
A job is a directory with job.json (persistent): brief, interpretation, ordered stages (inputs, outputs, status, attempts, errors, timings), tool invocation log and the final verdict.
Stages are skipped when already 'done' (checkpoint resume); a failed stage is retried with a DIFFERENT strategy (see STRATEGIES) up to a bound; the previous best output is kept.
Verdict: an asset is `gameplay_ready` only when every CRITICAL gate passes. Documented limitations are reported, never hidden.
Evidence class when run on the laptop by the installed app: local. In the sandbox: sandbox only."""
import secrets, argparse, json, os, pathlib, re, subprocess, sys, time, shutil
HERE = pathlib.Path(__file__).resolve().parent; WF = HERE.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(WF))
import opt_profiles

RULES = [  # (workflow, category, rig, keywords) first match wins
    ("environment", "modular_wall", None, r"\b(room|laboratory|lab|corridor|chamber|facility|modular (wall|floor|architecture))\b"),
    ("character", "major_creature", "humanoid", r"\b(creature|monster|marionette|entity|abomination)\b.*\b(humanoid|arms|legs|biped|fingers)\b|\b(humanoid|biped)\b.*\b(creature|monster)\b"),
    ("character", "major_creature", "quadruped", r"\b(quadruped|four[- ]legged|beast|dog|wolf)\b"),
    ("character", "major_creature", "humanoid", r"\b(creature|monster|entity|marionette)\b"),
    ("character", "player_character", "humanoid", r"\b(player character|player model|survivor|engineer character|npc|humanoid)\b"),
    ("prop", "large_machinery", None, r"\b(machine|machinery|pump|generator|console|reactor|turbine|engine)\b"),
    ("prop", "small_prop", None, r"\b(weapon|tool|wrench|keycard|flashlight|valve handle|battery)\b"),
    ("prop", "medium_prop", None, r".*")]


def interpret_brief(text, images=()):
    t = text.lower()
    try:
        import equipment_stage
        eq = equipment_stage.interpret({"name": text[:300], "category": "", "_description": text})
    except Exception: eq = None
    if eq and not re.search(r"\b(creature|monster|marionette|humanoid|cat|dog)\b", t):   # tools / mechanical / infrastructure / environments: deterministic route, no concept art, no rigging
        st = eq["family"] == "environment_station"
        return {"workflow": "station" if st else "equipment", "category": "environment_station" if st else "equipment", "rig_template": None, "height_m": None, "has_reference_images": bool(images),
                "needs_concept": False, "equipment": eq, "overrides_allowed": ["category", "family", "params", "quality", "profile", "asset_id", "seed"], "rules_version": 2}
    for wf, cat, rig, pat in RULES:
        if re.search(pat, t, re.S): break
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:m|metre|meter|metres|meters)\s*(?:tall|high)", t)
    return {"workflow": wf, "category": cat, "rig_template": rig, "height_m": float(m.group(1)) if m else None, "has_reference_images": bool(images),
            "needs_concept": wf != "environment" and not images, "overrides_allowed": ["category", "rig_template", "profile", "height_m", "asset_id"], "rules_version": 1}


WORKFLOWS = {"character": ["brief", "concept", "generate3d", "refine", "rig", "gate"], "prop": ["brief", "concept", "generate3d", "refine", "gate"],
             "environment": ["brief", "room_kit", "room_assemble", "room_qa", "gate"],
             "equipment": ["brief", "equipment_generate", "equipment_register", "gate"], "station": ["brief", "equipment_generate", "equipment_register", "gate"]}


class Job:
    def __init__(self, d): self.d = pathlib.Path(d); self.p = self.d / "job.json"; self.j = json.loads(self.p.read_text(encoding="utf-8"))
    def save(self): self.p.write_text(json.dumps(self.j, indent=1, default=str), encoding="utf-8")
    def stage(self, name): return next(s for s in self.j["stages"] if s["name"] == name)
    def log(self, m): print("[%s] %s" % (time.strftime("%H:%M:%S"), m), flush=True); self.j.setdefault("log", []).append("[%s] %s" % (time.strftime("%H:%M:%S"), m)); self.save()
    def tool(self, name, cmd, rc, seconds): self.j.setdefault("tool_invocations", []).append({"tool": name, "cmd": [str(c) for c in cmd][:12], "rc": rc, "seconds": round(seconds, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}); self.save()


def submit(workspace, brief, images=(), overrides=None, profile="automatic"):
    jid = "job-%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), secrets.token_hex(3)); d = pathlib.Path(workspace) / "jobs" / jid; d.mkdir(parents=True)  # unique even for two submits in one second
    ref = []
    for im in images: shutil.copy(im, d / pathlib.Path(im).name); ref.append(pathlib.Path(im).name)
    it = interpret_brief(brief, ref); it.update(overrides or {}); budget = opt_profiles.resolve((overrides or {}).get("asset_id", "job"), it["category"], profile)
    (d / "brief.txt").write_text(brief, encoding="utf-8")
    j = {"job_id": jid, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "brief": brief, "reference_images": ref, "interpretation": it, "profile": profile, "budget": budget,
         "stages": [{"name": n, "status": "pending", "attempts": 0, "history": []} for n in WORKFLOWS[it["workflow"]]], "state": "queued", "version": json.loads((WF / "VERSION.json").read_text()) if (WF / "VERSION.json").exists() else None}
    (d / "job.json").write_text(json.dumps(j, indent=1)); return d


def submit_reprocess(workspace, source_glb, brief, overrides=None, images=(), profile="automatic"):
    """A pipeline job that REUSES an existing generated mesh: concept and generate3d are recorded as reused (never re-run), so only refine and the
    later stages execute. This is how a downstream defect is repaired without paying for (or changing) the expensive source geometry."""
    src = pathlib.Path(source_glb)
    if src.suffix.lower() != ".glb" or not src.is_file(): raise ValueError("source must be an existing .glb file: %s" % src)
    ov = {"workflow": "prop", "rig_template": None}; ov.update(overrides or {})
    if ov["workflow"] not in ("prop", "character"): raise ValueError("reprocessing supports the prop and character workflows")
    d = submit(workspace, brief, images, overrides=ov, profile=profile); job = Job(d); now = time.strftime("%Y-%m-%dT%H:%M:%S")
    job.j["reprocess_of"] = {"source_glb": str(src), "source_bytes": src.stat().st_size, "note": "existing generated mesh reused; concept/3D generation not re-run"}
    for s in job.j["stages"]:
        if s["name"] == "concept" and not job.j["reference_images"]:
            s.update(status="done", outputs={"reference": None, "source": "not needed: existing generated mesh reused"}, finished=now); s["history"].append({"reused": True})
        if s["name"] == "generate3d":
            s.update(status="done", outputs={"raw_glb": str(src), "reused": True}, finished=now); s["history"].append({"reused": str(src)})
    job.save(); return d


def sh(job, name, cmd, timeout):
    t = time.time(); o = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout); job.tool(name, cmd, o.returncode, time.time() - t); return o


def blender(job, cfg, script, args, timeout):
    import worker  # same Blender runner the production worker uses
    t = time.time(); rc, lg = worker.run_blender(cfg, WF / "blender" / script, args, timeout); job.tool("blender:" + script, [script] + list(args), rc, time.time() - t); return rc, lg


NEG_BASE = "multiple views, turnaround, character sheet, text, watermark, extra limbs, cropped, robot, mechanical, skeleton, skull, exposed bones, ribcage, anatomy diagram, x-ray"
POS_PREFIX = "single full-body character concept art of an unclothed creature, plain light grey background, full body head to feet, front view, one figure only, "
CONCEPT_SCHEMA = {"type": "object", "properties": {"matches_brief": {"type": "integer"}, "skeleton_or_exposed_bones": {"type": "boolean"}, "single_full_body_figure": {"type": "boolean"}, "rig_friendly_pose": {"type": "boolean"}, "violates_brief_prohibitions": {"type": "boolean"}, "problems": {"type": "array", "items": {"type": "string"}}},
                  "required": ["matches_brief", "skeleton_or_exposed_bones", "single_full_body_figure", "rig_friendly_pose", "violates_brief_prohibitions", "problems"]}


def score_concept(r, brief):
    """Pure scoring rule (unit-tested). Hard rejects: not a single full figure; skeleton/exposed bones when the brief does not ask for bones."""
    wants_bones = bool(re.search(r"skelet|skull|bone", brief.lower()))
    if not r.get("single_full_body_figure"): return 0, "not a single full-body figure"
    if r.get("skeleton_or_exposed_bones") and not wants_bones: return 0, "skeleton/exposed bones but the brief does not ask for them"
    if r.get("violates_brief_prohibitions"): return 0, "shows something the brief prohibits: " + "; ".join(r.get("problems") or [])[:160]
    if int(r.get("matches_brief", 1)) < 3: return 0, "does not match the brief (score %s)" % r.get("matches_brief")
    return int(r.get("matches_brief", 1)) + (1 if r.get("rig_friendly_pose") else 0), "ok"


def extract_negatives(brief):
    """Prohibitions written in the brief ('No spikes, horns, fangs or blood', 'without wings') become negative-prompt terms automatically."""
    out = []
    for m in re.finditer(r"\b(?:no|without|never has|does not have)\s+([^.;]+)", brief, re.I):
        for t in re.split(r",|\bor\b|\band\b", m.group(1)):
            t = t.strip(" .")
            if 2 < len(t) < 30: out.append(t)
    return out


def select_concept(job, cfg, imgs, judge=None):
    """Judge every candidate with the local vision model; pick the best; if none is acceptable (score<3) raise so the stage retries with a stronger negative prompt."""
    scored = []
    if judge is None:
        import worker
        llm = worker.Ollama(cfg["ollama_url"])
        def judge(img):
            return llm.chat_json(cfg["models"]["vision"], [{"role": "user", "content": "The image is concept art for this brief: \"%s\". Judge it strictly. matches_brief 1-5 (5 = clearly the described creature). skeleton_or_exposed_bones: true if the figure is a skeleton, has a skull face or visible ribs/bones. violates_brief_prohibitions: true if the figure shows ANY feature the brief says it must not have (for example horns, spikes, claws, fangs, blood) or is dressed in clothes the brief does not mention. single_full_body_figure: true only if exactly one figure is visible head to feet. rig_friendly_pose: true if limbs are separated from the torso in a simple standing pose. List concrete problems." % job.j["brief"][:400]}], CONCEPT_SCHEMA, images=[str(img)])
    for img in imgs:
        try: r = judge(img); sc, why = score_concept(r, job.j["brief"])
        except Exception as e: r, sc, why = {"error": repr(e)[:200]}, None, "judge unavailable"
        scored.append({"image": str(img), "score": sc, "why": why, "judge": r})
    if all(x["score"] is None for x in scored):
        return {"reference": str(imgs[0]), "source": "SDXL first candidate (vision judge unavailable - NOT validated)", "candidates": scored}
    best = max((x for x in scored if x["score"] is not None), key=lambda x: x["score"])
    try:
        import gpusched; gpusched.unload_ollama(cfg["ollama_url"], job.log)
    except Exception as e: job.log("could not unload Ollama after judging: %r" % e)
    if best["score"] < 3: raise RuntimeError("no acceptable concept (best score %s): %s" % (best["score"], "; ".join(x["why"] for x in scored)))
    return {"reference": best["image"], "source": "SDXL, vision-judged best of %d" % len(imgs), "chosen_score": best["score"], "candidates": scored}


def run_stage(job, cfg, s):
    n = s["name"]; d = job.d; out = d / n; out.mkdir(exist_ok=True); it = job.j["interpretation"]; bud = job.j["budget"]
    if n == "brief": s["outputs"] = {"interpretation": it, "budget_lod_tris": bud["lod_tris"]}; return
    if n == "concept":
        refs = job.j["reference_images"]
        if refs: s["outputs"] = {"reference": str(d / refs[0]), "source": "user reference image"}; return
        opts = s.get("strategy_opts", {}); neg = ", ".join([NEG_BASE] + extract_negatives(job.j["brief"]) + ([opts["extra_negative"]] if opts.get("extra_negative") else []))
        pr = {"id": job.j["job_id"], "positive_common": POS_PREFIX + job.j["brief"][:260], "negative": neg, "candidates": [{"name": "A", "text": "neutral A-pose, both arms held slightly away from the body with hands open and visible, legs slightly apart"}], "seed_salt": opts.get("seed_salt", ""), "width": 832, "height": 1216, "steps": 30, "cfg": 6.5}
        (out / "prompts.json").write_text(json.dumps(pr)); o = sh(job, "concept_gen", [sys.executable, HERE / "concept_gen.py", "--config", WF / "config.json", "--prompts", out / "prompts.json", "--out", out, "--seeds", 3], 3600)
        imgs = sorted(out.glob("*_s?_*.png")); assert imgs, "no concept image produced: " + o.stdout[-300:]
        s["outputs"] = select_concept(job, cfg, imgs); return
    if n == "generate3d":
        ref = job.stage("concept")["outputs"]["reference"]; o = sh(job, "comfy_bench(TRELLIS)", [sys.executable, HERE / "comfy_bench.py", "--config", WF / "config.json", "--image", ref, "--out", out, "--label", "gen", "--seed", 56, "--target-res", 1024], 3600)
        g = sorted(out.rglob("*.glb")); assert g, "TRELLIS produced no GLB: " + o.stdout[-300:]; s["outputs"] = {"raw_glb": str(g[0])}; return
    if n == "refine":
        raw = job.stage("generate3d")["outputs"]["raw_glb"]; h = it.get("height_m"); opts = s.get("strategy_opts", {}); l = bud["lod_tris"]
        req = {"source_glb": raw, "out_name": "asset", "isolate": "none", "surface_smooth": opts.get("surface_smooth", 1), "allow_rotate": False, "max_tris": l[0], "lod_ratios": [l[1] / l[0], l[2] / l[0], (opts.get("lod3") or l[3]) / l[0]],
               "texture_size": bud["texture"][0] if isinstance(bud["texture"][0], int) else 2048, "pipeline": "v2"}
        if h: req["expected_dims"] = [h * 0.5, h * 0.215, h]
        (out / "refine_request.json").write_text(json.dumps(req)); rc, lg = blender(job, cfg, "refine.py", [out / "refine_request.json", out / "r"], cfg["blender_timeout_s"] * 3)
        rep = json.loads((out / "r" / "refine_report.json").read_text()); s["outputs"] = {"dir": str(out / "r"), "lod_tris": [rep["lod0"]["triangles"]] + [x["triangles"] for x in rep.get("lods", [])], "non_manifold_edges_lod0": rep["lod0"]["integrity"]["non_manifold_edges"], "options": opts, "defects": rep.get("defects", []), "blend_state": rep.get("blend_state")}; return
    if n == "rig":
        if not it.get("rig_template"): s["status"] = "skipped"; return
        import character_stage, worker
        def rb(c, script, args, timeout):  # same Blender runner, but every invocation is recorded in the job's tool log
            t = time.time(); rc, lg = worker.run_blender(c, script, args, timeout); job.tool("blender:" + pathlib.Path(str(script)).name, [pathlib.Path(str(script)).name] + [pathlib.Path(str(a)).name for a in args], rc, time.time() - t); return rc, lg
        r = character_stage.run(rb, cfg, WF / "blender", job.stage("refine")["outputs"]["dir"], "asset", template=it["rig_template"], log=job.log, max_tries=1)  # blend-scale retries were measured ineffective: one honest try
        s["outputs"] = {k: r.get(k) for k in ("ok", "best_try", "deformation", "clips", "unresolved", "bones")}; s["outputs"]["rigging_spec_requested"] = it.get("rigging_spec")
        try:
            rr = json.loads((pathlib.Path(job.stage("refine")["outputs"]["dir"]) / "character" / r["best_dir"] / "rig_report.json").read_text(encoding="utf-8")); s["outputs"]["rig_warnings"] = rr.get("warnings")
            bad = [w for w in rr.get("warnings") or [] if re.search(r"(arm|leg|limb)\b.*not found", w)]
            empty = [b for b in (rr.get("weights") or {}).get("bones_without_vertices") or [] if re.match(r"(upperarm|forearm|thigh|shin|calf)\.", b)]
            if empty: bad.append("limb bones own no vertices (arms/legs fused to torso or too thin): " + ", ".join(empty))  # skeleton cannot be fitted to this pose
        except Exception: bad = []
        if bad: raise RuntimeError("PoseNotRigFriendly: " + "; ".join(bad))
        return
    if n == "room_kit": rc, lg = blender(job, cfg, "room_kit.py", [out], cfg["blender_timeout_s"] * 3); assert (out / "kit_manifest.json").exists(), lg[-300:]; s["outputs"] = {"kit": str(out)}; return
    if n == "room_assemble": rc, lg = blender(job, cfg, "room_assemble.py", [out, "render=0"], cfg["blender_timeout_s"] * 3); assert (out / "assembly_summary.json").exists(), lg[-300:]; s["outputs"] = {"lab": str(out)}; return
    if n == "room_qa":
        o = sh(job, "room_qa", [sys.executable, WF / "blender" / "room_qa.py", d / "room_kit", d / "room_assemble", out / "room_qa.json"], 900); assert (out / "room_qa.json").exists(), o.stderr[-300:]
        q = json.loads((out / "room_qa.json").read_text()); s["outputs"] = {"kit_pass": q["all_kit_pieces_pass"], "variants": {k: v["pass"] for k, v in q["variants"].items()}, "unverified": q.get("unverified")}; return
    if n == "equipment_generate":
        import equipment_stage, worker   # SHARED stage implementation (also used by the concept worker)
        eq = it["equipment"]; tag = re.sub(r"[^A-Za-z0-9_.-]", "_", it.get("asset_id") or job.j["job_id"]); gd = out / "gen"
        extra = dict(it.get("params") or {}); extra["seed"] = it.get("seed", extra.get("seed", 1)) if eq["family"] == "environment_station" else extra.get("seed")
        extra = {k: v for k, v in extra.items() if v is not None}
        t0 = time.time(); rec = equipment_stage.generate(cfg, {"id": tag, "revision": 1, "name": it.get("asset_id") or tag, "_hash": job.j["job_id"], "_images": []}, eq, gd, worker.run_blender, "Studio job " + job.j["job_id"], str(d), extra); job.tool("blender:equipment", [eq["family"]], 0, time.time() - t0)
        c1 = rec["candidates"][0]; s["outputs"] = {"dir": str(gd), "family": eq["family"], "params": rec["params_used"], "qa_pass": c1["valid"], "failures": c1["failures"], "record": rec, "features": eq.get("features")}
        if not c1["valid"]: raise RuntimeError("generator QA failed: %s" % (c1["failures"][:5],))
        return
    if n == "equipment_register":
        import equipment_stage; so = job.stage("equipment_generate")["outputs"]
        s["outputs"] = {"library_entry": str(equipment_stage.register(cfg["workspace"], so["record"], so["dir"])), "registered": True}; return
    if n == "gate": return


# failure-specific strategies: (stage, failure test) -> next options. Each differs MEANINGFULLY from the last; bounded by MAX_TRIES.
STRATEGIES = {"refine": [{"surface_smooth": 2}, {"surface_smooth": 3, "lod3": None}], "concept": [{"extra_negative": "clothing, shirt, shorts, boots, costume, horns, elf ears, makeup, cosplay, human wearing clothes, bare ribs, gore"}, {"extra_negative": "clothing, costume, horns, antlers, demon, devil, elf, claws, long nails, face paint, tattoos, skull, undead"}]}
MAX_TRIES = 3


EVIDENCE_STAGES = ("refine", "rig", "room_qa", "equipment_generate")   # stages whose recorded outputs the gate reads


def evidence_ok(s):
    return s["name"] not in EVIDENCE_STAGES or isinstance(s.get("outputs"), dict) and bool(s["outputs"])


def gate(job):
    """Critical gates decide gameplay_ready. Anything unresolved is listed as a blocker."""
    blockers, notes = [], []; st = {s["name"]: s for s in job.j["stages"]}; it = job.j["interpretation"]
    for s in job.j["stages"]:
        if s["name"] == "gate": continue
        if s["status"] == "failed": blockers.append("stage %s failed: %s" % (s["name"], (s.get("error") or "")[:200]))
        elif s["status"] not in ("done", "skipped"): blockers.append("stage %s is incomplete (status %s)" % (s["name"], s["status"]))
        elif s["status"] == "done" and not evidence_ok(s): blockers.append("stage %s is marked done but its evidence (outputs) is missing" % s["name"])
    rf = st.get("refine")
    if rf and rf["status"] == "done" and evidence_ok(rf):
        o = rf["outputs"]
        if o["non_manifold_edges_lod0"]: notes.append("LOD0 has %d non-manifold edge(s)" % o["non_manifold_edges_lod0"])
        for d in o.get("defects", []):
            msg = "%s on %s: %s" % (d["kind"], d["lod"], d.get("meaning") or d.get("action") or "")
            (blockers if d["kind"] in ("decimation_stalled", "uv_coverage_low", "bake_ray_misses") else notes).append("needs repair - " + msg if d["kind"] != "noisy_surface_shading" else msg)
    rg = st.get("rig")
    if rg and rg["status"] == "done" and evidence_ok(rg):
        o = rg["outputs"]
        if o["deformation"]["failed"]: blockers.append("deformation tests failed: %s" % ", ".join(o["deformation"]["failed"]))
        if o["clips"]["failed"]: blockers.append("animation clips failed: %s" % ", ".join(o["clips"]["failed"]))
    eg = st.get("equipment_generate")
    if eg and eg["status"] == "done" and evidence_ok(eg):
        if not eg["outputs"]["qa_pass"]: blockers.append("generator QA failed: %s" % eg["outputs"]["failures"][:5])
        notes.append("geometry/layout QA only: NOT visually reviewed, NOT validated in Unity, NOT production-ready")
        for f in eg["outputs"].get("features") or []:
            if f["status"] != "supported": notes.append("requested feature %r is %s" % (f["feature"], f["status"]))
    ra = st.get("room_qa")
    if ra and ra["status"] == "done" and evidence_ok(ra):
        if not ra["outputs"]["kit_pass"]: blockers.append("kit pieces failed QA")
        blockers += ["variant %s failed QA" % k for k, v in ra["outputs"]["variants"].items() if not v]
        notes.append("not verified: Unity import, live ProcGen manifest fit, navmesh")
    notes.append("Unity import/performance NOT tested (no Unity access)")
    # technical QA and owner approval are separate: this gate only decides technical QA. gameplay_ready is kept as a legacy alias of technical_qa_passed.
    job.j["verdict"] = {"technical_qa_passed": not blockers, "owner_approval": job.j.get("owner_approval", "not given"), "gameplay_ready": not blockers, "blockers": blockers, "notes": notes}


POSE_NEG = "arms hanging in front of the body, arms crossed, hands touching the body, arms behind the back, hands in pockets"
UPSTREAM = ["concept", "generate3d", "refine", "rig"]   # a rig-pose failure is repaired by regenerating from the concept with a different seed and an explicit A-pose negative
MAX_UPSTREAM = 2


def run(jobdir, cfg=None):
    job = Job(jobdir); cfg = cfg or json.load(open(WF / "config.json")); job.j["state"] = "running"; job.j["started"] = job.j.get("started") or time.strftime("%Y-%m-%dT%H:%M:%S"); job.save()
    i = 0
    while i < len(job.j["stages"]):
        s = job.j["stages"][i]
        if s["status"] == "done" and not evidence_ok(s):  # resume: a done stage without its evidence is not done
            s["history"].append({"resume_check": "done without outputs; re-running"}); s["status"] = "pending"; s["attempts"] = 0; job.log("stage %s was marked done without evidence; re-running" % s["name"]); job.save()
        if s["status"] in ("done", "skipped"): i += 1; continue
        if s["name"] != "gate" and s["status"] == "running" and s["attempts"] >= MAX_TRIES:  # crash during the final attempt: never silently skipped
            s["status"] = "failed"; s["error"] = "interrupted during final attempt %d (process crash); resume does not skip it" % s["attempts"]; s["history"].append({"attempt": s["attempts"], "error": s["error"]}); job.save()
        if s["name"] == "gate":
            open_ = [x["name"] for x in job.j["stages"] if x["name"] != "gate" and x["status"] not in ("done", "skipped")]
            if open_:
                job.j["state"] = "failed"; job.log("gate not run: incomplete required stage(s) %s" % ", ".join(open_)); gate(job); job.save(); return job
            s["status"] = "running"; gate(job); s["status"] = "done"; job.save(); i += 1; continue
        reset = False
        while s["attempts"] < MAX_TRIES:
            s["attempts"] += 1; s["status"] = "running"; s["started"] = time.strftime("%Y-%m-%dT%H:%M:%S"); job.save(); t = time.time(); job.log("stage %s attempt %d" % (s["name"], s["attempts"]))
            try:
                run_stage(job, cfg, s); s["status"] = s["status"] if s["status"] == "skipped" else "done"; s.pop("error", None); s["seconds"] = round(time.time() - t, 1); job.save(); break
            except Exception as e:
                s["error"] = repr(e)[:500]; s["status"] = "failed"; s["history"].append({"attempt": s["attempts"], "error": s["error"]})
                if "PoseNotRigFriendly" in s["error"] and job.j.get("upstream_resets", 0) < MAX_UPSTREAM:
                    n = job.j["upstream_resets"] = job.j.get("upstream_resets", 0) + 1; job.log("%s -> regenerating from the concept stage with a new seed and an A-pose negative (upstream repair %d/%d)" % (s["error"][:140], n, MAX_UPSTREAM))
                    for st in job.j["stages"]:
                        if st["name"] in UPSTREAM: st["history"].append({"upstream_reset": n, "previous_status": st["status"]}); st["status"] = "pending"; st["attempts"] = 0; st.pop("error", None)
                    job.stage("concept")["strategy_opts"] = {"seed_salt": "u%d" % n, "extra_negative": POSE_NEG}; job.save(); s = job.stage("concept"); i = job.j["stages"].index(s) - 1; reset = True; break
                strat = STRATEGIES.get(s["name"], []); k = s["attempts"] - 1
                if k < len(strat): s["strategy_opts"] = strat[k]; job.log("stage %s failed (%s); retrying with different strategy %s" % (s["name"], s["error"][:120], strat[k]))
                else: job.log("stage %s failed with no further strategy: %s" % (s["name"], s["error"][:160])); job.save(); break
                job.save()
        if not reset and s["status"] not in ("done", "skipped"):  # failed OR left incomplete: stop, never advance
            if s["status"] != "failed": s["status"] = "failed"; s["error"] = s.get("error") or "stage did not complete"
            job.j["state"] = "failed"; job.log("job stopped at %s; completed stages are kept; fix and resume with `run`" % s["name"]); gate(job); job.save(); return job
        i += 1
    job.j["state"] = "completed"; job.j["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S"); job.save(); return job


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd")
    a = sp.add_parser("submit"); a.add_argument("--brief", required=True); a.add_argument("--image", action="append", default=[]); a.add_argument("--profile", default="automatic"); a.add_argument("--run", action="store_true")
    r = sp.add_parser("run"); r.add_argument("job_dir"); i = sp.add_parser("interpret"); i.add_argument("--brief", required=True)
    x = ap.parse_args(); cfg = json.load(open(WF / "config.json"))
    if x.cmd == "interpret": print(json.dumps(interpret_brief(pathlib.Path(x.brief).read_text(encoding="utf-8")), indent=1))
    elif x.cmd == "submit":
        d = submit(cfg["workspace"], pathlib.Path(x.brief).read_text(encoding="utf-8"), x.image, profile=x.profile); print(d)
        if x.run: run(d, cfg)
    elif x.cmd == "run": job = run(x.job_dir, cfg); print(json.dumps(job.j.get("verdict"), indent=1))
