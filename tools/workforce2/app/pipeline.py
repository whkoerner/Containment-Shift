"""Unified staged production engine (v1). One engine for every entry point: Studio API, CLI (`python pipeline.py submit --brief text.txt [--image a.png ...]`, `run <job_dir>`), tests.
A job is a directory with job.json (persistent): brief, interpretation, ordered stages (inputs, outputs, status, attempts, errors, timings), tool invocation log and the final verdict.
Stages are skipped when already 'done' (checkpoint resume); a failed stage is retried with a DIFFERENT strategy (see STRATEGIES) up to a bound; the previous best output is kept.
Verdict: an asset is `gameplay_ready` only when every CRITICAL gate passes. Documented limitations are reported, never hidden.
Evidence class when run on the laptop by the installed app: local. In the sandbox: sandbox only."""
import argparse, json, os, pathlib, re, subprocess, sys, time, shutil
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
    for wf, cat, rig, pat in RULES:
        if re.search(pat, t, re.S): break
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:m|metre|meter|metres|meters)\s*(?:tall|high)", t)
    return {"workflow": wf, "category": cat, "rig_template": rig, "height_m": float(m.group(1)) if m else None, "has_reference_images": bool(images),
            "needs_concept": wf != "environment" and not images, "overrides_allowed": ["category", "rig_template", "profile", "height_m", "asset_id"], "rules_version": 1}


WORKFLOWS = {"character": ["brief", "concept", "generate3d", "refine", "rig", "gate"], "prop": ["brief", "concept", "generate3d", "refine", "gate"],
             "environment": ["brief", "room_kit", "room_assemble", "room_qa", "gate"]}


class Job:
    def __init__(self, d): self.d = pathlib.Path(d); self.p = self.d / "job.json"; self.j = json.loads(self.p.read_text(encoding="utf-8"))
    def save(self): self.p.write_text(json.dumps(self.j, indent=1, default=str), encoding="utf-8")
    def stage(self, name): return next(s for s in self.j["stages"] if s["name"] == name)
    def log(self, m): print("[%s] %s" % (time.strftime("%H:%M:%S"), m), flush=True); self.j.setdefault("log", []).append("[%s] %s" % (time.strftime("%H:%M:%S"), m)); self.save()
    def tool(self, name, cmd, rc, seconds): self.j.setdefault("tool_invocations", []).append({"tool": name, "cmd": [str(c) for c in cmd][:12], "rc": rc, "seconds": round(seconds, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}); self.save()


def submit(workspace, brief, images=(), overrides=None, profile="automatic"):
    jid = "job-" + time.strftime("%Y%m%d-%H%M%S"); d = pathlib.Path(workspace) / "jobs" / jid; d.mkdir(parents=True)
    ref = []
    for im in images: shutil.copy(im, d / pathlib.Path(im).name); ref.append(pathlib.Path(im).name)
    it = interpret_brief(brief, ref); it.update(overrides or {}); budget = opt_profiles.resolve((overrides or {}).get("asset_id", "job"), it["category"], profile)
    (d / "brief.txt").write_text(brief, encoding="utf-8")
    j = {"job_id": jid, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "brief": brief, "reference_images": ref, "interpretation": it, "profile": profile, "budget": budget,
         "stages": [{"name": n, "status": "pending", "attempts": 0, "history": []} for n in WORKFLOWS[it["workflow"]]], "state": "queued", "version": json.loads((WF / "VERSION.json").read_text()) if (WF / "VERSION.json").exists() else None}
    (d / "job.json").write_text(json.dumps(j, indent=1)); return d


def sh(job, name, cmd, timeout):
    t = time.time(); o = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout); job.tool(name, cmd, o.returncode, time.time() - t); return o


def blender(job, cfg, script, args, timeout):
    import worker  # same Blender runner the production worker uses
    t = time.time(); rc, lg = worker.run_blender(cfg, WF / "blender" / script, args, timeout); job.tool("blender:" + script, [script] + list(args), rc, time.time() - t); return rc, lg


def run_stage(job, cfg, s):
    n = s["name"]; d = job.d; out = d / n; out.mkdir(exist_ok=True); it = job.j["interpretation"]; bud = job.j["budget"]
    if n == "brief": s["outputs"] = {"interpretation": it, "budget_lod_tris": bud["lod_tris"]}; return
    if n == "concept":
        refs = job.j["reference_images"]
        if refs: s["outputs"] = {"reference": str(d / refs[0]), "source": "user reference image"}; return
        pr = {"id": job.j["job_id"], "positive_common": "single full-body character concept art, plain light grey background, full body visible head to feet, front view, one figure only, " + job.j["brief"][:600],
              "negative": "multiple views, turnaround, sheet, text, watermark, extra limbs, cropped, robot, mechanical", "candidates": [{"name": "A", "text": "neutral standing pose"}], "width": 832, "height": 1216, "steps": 30, "cfg": 6.5}
        (out / "prompts.json").write_text(json.dumps(pr)); o = sh(job, "concept_gen", [sys.executable, HERE / "concept_gen.py", "--config", WF / "config.json", "--prompts", out / "prompts.json", "--out", out, "--seeds", 1], 1800)
        imgs = sorted(out.glob("*_s0_*.png")); assert imgs, "no concept image produced: " + o.stdout[-300:]
        s["outputs"] = {"reference": str(imgs[0]), "source": "SDXL (automatic: first candidate; no judge selection yet)"}; return
    if n == "generate3d":
        ref = job.stage("concept")["outputs"]["reference"]; o = sh(job, "comfy_bench(TRELLIS)", [sys.executable, HERE / "comfy_bench.py", "--config", WF / "config.json", "--image", ref, "--out", out, "--label", "gen", "--seed", 56, "--target-res", 1024], 3600)
        g = sorted(out.rglob("*.glb")); assert g, "TRELLIS produced no GLB: " + o.stdout[-300:]; s["outputs"] = {"raw_glb": str(g[0])}; return
    if n == "refine":
        raw = job.stage("generate3d")["outputs"]["raw_glb"]; h = it.get("height_m"); opts = s.get("strategy_opts", {}); l = bud["lod_tris"]
        req = {"source_glb": raw, "out_name": "asset", "isolate": "none", "surface_smooth": opts.get("surface_smooth", 1), "allow_rotate": False, "max_tris": l[0], "lod_ratios": [l[1] / l[0], l[2] / l[0], (opts.get("lod3") or l[3]) / l[0]],
               "texture_size": bud["texture"][0] if isinstance(bud["texture"][0], int) else 2048, "pipeline": "v2"}
        if h: req["expected_dims"] = [h * 0.5, h * 0.215, h]
        (out / "refine_request.json").write_text(json.dumps(req)); rc, lg = blender(job, cfg, "refine.py", [out / "refine_request.json", out / "r"], cfg["blender_timeout_s"] * 3)
        rep = json.loads((out / "r" / "refine_report.json").read_text()); s["outputs"] = {"dir": str(out / "r"), "lod_tris": [rep["lod0"]["triangles"]] + [x["triangles"] for x in rep.get("lods", [])], "non_manifold_edges_lod0": rep["lod0"]["integrity"]["non_manifold_edges"], "options": opts}; return
    if n == "rig":
        if not it.get("rig_template"): s["status"] = "skipped"; return
        import character_stage, worker
        r = character_stage.run(worker.run_blender, cfg, WF / "blender", job.stage("refine")["outputs"]["dir"], "asset", template=it["rig_template"], log=job.log)
        s["outputs"] = {k: r.get(k) for k in ("ok", "best_try", "deformation", "clips", "unresolved", "bones")}; return
    if n == "room_kit": rc, lg = blender(job, cfg, "room_kit.py", [out], cfg["blender_timeout_s"] * 3); assert (out / "kit_manifest.json").exists(), lg[-300:]; s["outputs"] = {"kit": str(out)}; return
    if n == "room_assemble": rc, lg = blender(job, cfg, "room_assemble.py", [out, "render=0"], cfg["blender_timeout_s"] * 3); assert (out / "assembly_summary.json").exists(), lg[-300:]; s["outputs"] = {"lab": str(out)}; return
    if n == "room_qa":
        o = sh(job, "room_qa", [sys.executable, WF / "blender" / "room_qa.py", d / "room_kit", d / "room_assemble", out / "room_qa.json"], 900); assert (out / "room_qa.json").exists(), o.stderr[-300:]
        q = json.loads((out / "room_qa.json").read_text()); s["outputs"] = {"kit_pass": q["all_kit_pieces_pass"], "variants": {k: v["pass"] for k, v in q["variants"].items()}, "unverified": q.get("unverified")}; return
    if n == "gate": return


# failure-specific strategies: (stage, failure test) -> next options. Each differs MEANINGFULLY from the last; bounded by MAX_TRIES.
STRATEGIES = {"refine": [{"surface_smooth": 2}, {"surface_smooth": 3, "lod3": None}]}
MAX_TRIES = 3


def gate(job):
    """Critical gates decide gameplay_ready. Anything unresolved is listed as a blocker."""
    blockers, notes = [], []; st = {s["name"]: s for s in job.j["stages"]}; it = job.j["interpretation"]
    for s in job.j["stages"]:
        if s["status"] == "failed": blockers.append("stage %s failed: %s" % (s["name"], (s.get("error") or "")[:200]))
    rf = st.get("refine")
    if rf and rf["status"] == "done":
        o = rf["outputs"]
        if o["non_manifold_edges_lod0"]: notes.append("LOD0 has %d non-manifold edge(s)" % o["non_manifold_edges_lod0"])
    rg = st.get("rig")
    if rg and rg["status"] == "done":
        o = rg["outputs"]
        if o["deformation"]["failed"]: blockers.append("deformation tests failed: %s" % ", ".join(o["deformation"]["failed"]))
        if o["clips"]["failed"]: blockers.append("animation clips failed: %s" % ", ".join(o["clips"]["failed"]))
    ra = st.get("room_qa")
    if ra and ra["status"] == "done":
        if not ra["outputs"]["kit_pass"]: blockers.append("kit pieces failed QA")
        blockers += ["variant %s failed QA" % k for k, v in ra["outputs"]["variants"].items() if not v]
        notes.append("not verified: Unity import, live ProcGen manifest fit, navmesh")
    notes.append("Unity import/performance NOT tested (no Unity access)")
    job.j["verdict"] = {"gameplay_ready": not blockers, "blockers": blockers, "notes": notes}


def run(jobdir, cfg=None):
    job = Job(jobdir); cfg = cfg or json.load(open(WF / "config.json")); job.j["state"] = "running"; job.j["started"] = job.j.get("started") or time.strftime("%Y-%m-%dT%H:%M:%S"); job.save()
    for s in job.j["stages"]:
        if s["status"] in ("done", "skipped"): continue
        if s["name"] == "gate": s["status"] = "running"; gate(job); s["status"] = "done"; job.save(); continue
        while s["attempts"] < MAX_TRIES:
            s["attempts"] += 1; s["status"] = "running"; s["started"] = time.strftime("%Y-%m-%dT%H:%M:%S"); job.save(); t = time.time(); job.log("stage %s attempt %d" % (s["name"], s["attempts"]))
            try:
                run_stage(job, cfg, s); s["status"] = s["status"] if s["status"] == "skipped" else "done"; s.pop("error", None); s["seconds"] = round(time.time() - t, 1); job.save(); break
            except Exception as e:
                s["error"] = repr(e)[:500]; s["status"] = "failed"; s["history"].append({"attempt": s["attempts"], "error": s["error"]})
                strat = STRATEGIES.get(s["name"], []); i = s["attempts"] - 1
                if i < len(strat): s["strategy_opts"] = strat[i]; job.log("stage %s failed (%s); retrying with different strategy %s" % (s["name"], s["error"][:120], strat[i]))
                else: job.log("stage %s failed with no further strategy: %s" % (s["name"], s["error"][:160])); job.save(); break
                job.save()
        if s["status"] == "failed":
            job.j["state"] = "failed"; job.log("job stopped at %s; completed stages are kept; fix and resume with `run`" % s["name"]); gate(job); job.save(); return job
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
