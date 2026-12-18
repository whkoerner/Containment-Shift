"""ComfyUI production path for the Asset Studio worker. Uses the SAME SQLite queue/task rows as every other method (no second queue).

Per production task (one approved concept revision):
  1. reference preparation: BiRefNet mask of the uploaded artwork -> one clean crop per separate subject (prep_crops.py). Text, labels,
     panels and other views never reach the reconstruction model. Originals are never modified.
  2. rounds of generation attempts (pinned TRELLIS.2 workflow; crop x seed plan). GPU order per round: unload workforce Ollama ->
     ComfyUI generates the round -> /free + stop own server -> Blender refinement on CPU (bounded repairs) -> Ollama vision judge -> unload.
  3. adaptive plan: later rounds favour the crop whose candidates scored best; stops early when an excellent candidate exists.
  4. keep the best candidate + one meaningful variation in awaiting_review; EVERY attempt (failed ones too) stays on disk and is indexed.
Models never write code; they only score images. The only parameters that change are validated workflow slots and refine options."""
import json, os, pathlib, shutil, subprocess, sys, time
import comfy, gpusched

LOW_MEM = {"steps_shape": 12, "steps_structure": 8, "remesh_resolution": 512, "decimate_faces": 120000}  # verified lower-memory fallback
PROFILES = {"fast": {"attempts": 2, "round": 2, "repairs": 1, "keep": 1},
            "balanced": {"attempts": 4, "round": 2, "repairs": 2, "keep": 2},
            "quality": {"attempts": 12, "round": 4, "repairs": 4, "keep": 2},
            "maximum": {"attempts": 30, "round": 6, "repairs": 4, "keep": 2}}
# (preferred, provisional maximum) relative size error; proposals, configurable in config.json -> comfyui.tolerances
TOLERANCES = {"organic": (0.15, 0.25), "decorative": (0.30, 0.45), "prop": (0.10, 0.20), "machinery": (0.05, 0.08), "architecture": (0.03, 0.05)}
JUDGE_SCHEMA = {"type": "object", "required": ["score", "same_creature_or_object", "duplicate_or_extra_bodies", "missing_features", "notes"],
                "properties": {"score": {"type": "integer"}, "same_creature_or_object": {"type": "boolean"}, "duplicate_or_extra_bodies": {"type": "boolean"},
                               "missing_features": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}}}


def category_class(c):
    t = " ".join(str(c.get(k) or "") for k in ("category", "name", "asset_class")).lower()
    if any(w in t for w in ("creature", "organic", "character", "entity", "animal", "monster", "plant")): return "organic"
    if any(w in t for w in ("room", "wall", "module", "architecture", "corridor", "floor", "door frame", "stair")): return "architecture"
    if any(w in t for w in ("machine", "pump", "equipment", "valve", "generator", "console", "panel")): return "machinery"
    if any(w in t for w in ("decor", "decoration", "clutter")): return "decorative"
    return "prop"


def comfy_available(cfg, c):
    cc = cfg.get("comfyui") or {}
    return bool(cc.get("enabled")) and bool(c.get("_images")) and comfy.ComfyServer(cc).installed()


def stale_cancel(cfg, t, log):
    """Interrupted-job recovery: a previous run left a ComfyUI prompt id on this task; cancel it if the server is still alive."""
    pid = t.get("comfy_prompt_id")
    if not pid: return
    try:
        cl = comfy.Comfy("http://127.0.0.1:%d" % int((cfg.get("comfyui") or {}).get("port", 8188)))
        if cl.alive(): cl.cancel(pid); log("recovery: cancelled stale ComfyUI prompt %s" % pid)
    except Exception as e: log("recovery: stale prompt check failed: %r" % e)


def _wm():
    return sys.modules.get("worker") or sys.modules["__main__"]


def _dump(obj, p):
    with open(p, "w", encoding="utf-8") as f: json.dump(obj, f, indent=1, default=str)


def prepare_references(w, srv, c, refdir):
    """Clean single-subject crops of the first reference image (cached per run). Falls back to the original image."""
    refdir.mkdir(parents=True, exist_ok=True); rp = refdir / "reference_prep.json"
    src = pathlib.Path(c["_images"][0])
    if not rp.exists():
        try:
            cl = srv.start()
            r = comfy.run_generation(cl, "bg_mask", str(src), {}, refdir / "mask")
            mask = next(f for f in r["files"] if f.lower().endswith(".png"))
            p = subprocess.run([str(srv.py), "-I", str(_wm().HERE.parent / "comfy" / "tools" / "prep_crops.py"), str(src), mask, str(refdir), "8"],
                               capture_output=True, text=True, timeout=300, creationflags=0x08000000 if os.name == "nt" else 0)
            if p.returncode != 0: raise RuntimeError(p.stderr[-400:])
        except Exception as e:
            w.log("reference preparation failed (%r); using the original image" % e)
            _dump({"source": str(src), "crops": [], "error": repr(e)[:300], "selected": None}, rp)
    rep = json.loads(rp.read_text(encoding="utf-8"))
    pool = [{"path": str(refdir / x["file"]), "name": x["file"], "share": x["share_of_foreground"]} for x in rep.get("crops", []) if x["share_of_foreground"] >= 0.05][:4]
    want = c.get("comfy_reference")  # owner choice: a crop file name (crop_03.png) or a reference image name in the revision
    if want:
        hit = [p for p in pool if p["name"] == want]
        if not hit and (pathlib.Path(c["_images"][0]).parent / want).exists():
            hit = [{"path": str(pathlib.Path(c["_images"][0]).parent / want), "name": want, "share": 1.0}]
        if hit: pool = hit + [p for p in pool if p["name"] != want]
    if not pool: pool = [{"path": str(src), "name": src.name, "share": 1.0}]
    return pool, rep


def plan_round(pool, scores, n, seed0, used):
    """Round 1: the main crop gets half, other crops one each. Later rounds: favour crops with the best mean judge score."""
    if not scores:
        order = [pool[0]] * max(1, (n + 1) // 2) + pool[1:]
    else:
        ranked = sorted(pool, key=lambda p: -(sum(scores.get(p["name"], [0])) / max(1, len(scores.get(p["name"], [0])))))
        order = [ranked[0]] * max(1, (n + 1) // 2) + ranked[1:] + ranked
    out = []
    for p in order:
        if len(out) >= n: break
        s = seed0 + 17 * (used + len(out))
        out.append((p, s))
    return out


def judge(w, crop, previews):
    """Preliminary automated opinion from the local vision model (Ollama). Never an approval."""
    imgs = [crop] + [p for p in previews if p.endswith(("_three_quarter.png", "_side.png", "_front.png"))][:3]
    try:
        r = w.llm.chat_json(w.cfg["models"]["vision"], [{"role": "user", "content":
            "Image 1 is the approved concept art of ONE subject. The other images are renders of a 3D model made from it. Score 1-5 how well the model "
            "matches the concept (silhouette, proportions, distinctive features). Report whether it is the same creature/object, whether the model contains "
            "duplicate or extra bodies, and which concept features are missing (e.g. lower teeth, spines, claws). Be strict and only describe what is visible."}],
            JUDGE_SCHEMA, images=imgs)
        r["score"] = max(1, min(5, int(r.get("score", 1))))
        return r
    except Exception as e:
        return {"error": repr(e)[:300], "score": None}


def refine_with_repairs(w, cfg, glb, ad, tag, expected, max_tris, cls, max_rep, tol):
    """Trusted Blender refinement + validation; up to max_rep bounded repairs. Never stretches non-uniformly."""
    run_blender = _wm().run_blender; HERE = _wm().HERE
    opts = {"isolate": "none", "surface_smooth": 0}; history = []
    for r in range(max_rep + 1):
        od = ad / ("refined" if r == 0 else "refined-r%d" % r)
        req = dict(source_glb=str(glb), out_name=tag + ("" if r == 0 else "_r%d" % r), expected_dims=expected, max_tris=max_tris,
                   texture_size=int((cfg.get("comfyui") or {}).get("texture_size", 2048)), **opts)
        _dump(req, ad / ("refine_request%s.json" % ("" if r == 0 else "_r%d" % r)))
        rc, log = run_blender(cfg, HERE.parent / "blender" / "refine.py", [ad / ("refine_request%s.json" % ("" if r == 0 else "_r%d" % r)), od], cfg["blender_timeout_s"] * 2)
        rp = od / "refine_report.json"; fails, warns, rep = [], [], {}
        try: rep = json.loads(rp.read_text(encoding="utf-8"))
        except Exception: pass
        if rc != 0 or not rep or "error" in rep:
            fails.append("Blender refinement failed rc=%s: %s" % (rc, (rep.get("error") if rep else log[-300:])))
        else:
            l0 = rep["lod0"]; ig = l0["integrity"]; comps = (rep.get("components") or {}).get("by_kind") or {}
            if comps.get("separate_subject"): fails.append("%d separate full-size subject(s) besides the main body (duplicate views from a sheet)" % comps["separate_subject"])
            if ig["non_manifold_edges"]: fails.append("non-manifold edges: %d" % ig["non_manifold_edges"])
            if l0["triangles"] > max_tris: fails.append("triangles %d > %d" % (l0["triangles"], max_tris))
            if expected:
                rel = max(abs(l0["dims_m"][i] - expected[i]) / expected[i] for i in range(3)); rep["dims_rel_err"] = round(rel, 3)
                if rel > tol[1]: fails.append("size %s vs %s: %.0f%% off (%s maximum %.0f%%; creatures are never stretched to fit)" % (l0["dims_m"], expected, rel * 100, cls, tol[1] * 100))
                elif rel > tol[0]: warns.append("provisional size: %.0f%% off (%s preferred %.0f%%)" % (rel * 100, cls, tol[0] * 100))
            if comps.get("attached"): warns.append("%d attached separate part(s) kept (teeth/claws/spines are legitimate)" % comps["attached"])
        history.append({"repair": r, "dir": od.name, "options": dict(opts), "failures": fails, "warnings": warns})
        if not fails: return {"ok": True, "dir": od, "report": rep, "warnings": warns, "history": history}
        nxt = dict(opts)
        if any("separate full-size" in f for f in fails): nxt["isolate"] = "main_subject"
        elif any("non-manifold" in f for f in fails) and opts["surface_smooth"] < 2: nxt["surface_smooth"] = opts["surface_smooth"] + 1
        if nxt == opts: break  # nothing a bounded repair can change (e.g. proportions): stop, keep evidence
        opts = nxt
    return {"ok": False, "dir": od, "report": rep, "warnings": warns, "history": history, "failures": fails}


def archive_previous(dest):
    """Never overwrite earlier candidates: move an existing review folder into awaiting_review/_history."""
    if dest.exists():
        h = dest.parent / "_history"; h.mkdir(exist_ok=True)
        shutil.move(str(dest), str(h / ("%s-%s" % (dest.name, time.strftime("%Y%m%d-%H%M%S")))))


def process_comfy(w, t, c, out, reason, t_start, expected, max_tris, n_var):
    tid, cid, cfg, db = t["id"], c["id"], w.cfg, w.db
    cc = cfg.get("comfyui") or {}
    prof_name = c.get("quality_profile") or cfg.get("quality_profile", "quality")
    prof = dict(PROFILES.get(prof_name, PROFILES["quality"]))
    override = c.get("max_generation_attempts") or cc.get("max_generation_attempts")
    if override: prof["attempts"] = max(1, min(int(override), 60))
    cls = c.get("validation_class") or category_class(c)
    tol = tuple((cc.get("tolerances") or {}).get(cls) or TOLERANCES[cls])
    stale_cancel(cfg, t, w.log); w.ctl.clear_cancel()  # a leftover Cancel from an earlier task must not cancel this one
    run = out / ("run-%s" % time.strftime("%Y%m%d-%H%M%S")); run.mkdir(parents=True, exist_ok=True)
    srv = comfy.ComfyServer(cc, w.log); attempts, scores = [], {}
    live = cfg.get("view_mode") == "live"; viewer = {"p": None}
    _dump({"profile": prof_name, "budget": prof, "class": cls, "tolerance": tol, "started": time.strftime("%Y-%m-%d %H:%M:%S")}, run / "run.json")
    def index():
        _dump({"concept_id": cid, "revision": c["revision"], "task_id": tid, "profile": prof_name, "budget": prof, "class": cls, "tolerance": tol,
               "attempts": attempts}, run / "attempts_index.json")
    try:
        w.stage(tid, cid, "unloading language models for the GPU", engine="comfyui", attempt=0, max_attempts=prof["attempts"], profile=prof_name, run_dir=str(run))
        gpusched.unload_ollama(cfg["ollama_url"], w.log)
        w.stage(tid, cid, "preparing reference (isolating one view)", engine="comfyui", run_dir=str(run))
        pool, prep = prepare_references(w, srv, c, run / "refs")
        w.log("task %d: %d reference crop(s) %s" % (tid, len(pool), [p["name"] for p in pool]))
        seed0 = int(c.get("seed", 56)); cancelled = False
        while len(attempts) < prof["attempts"]:
            if w.ctl.cancel_requested(tid): cancelled = True
            if cancelled or not w.ctl.gate() or w.ctl.stop_requested(): break
            n = min(prof["round"], prof["attempts"] - len(attempts))
            batch = []
            for crop, seed in plan_round(pool, scores, n, seed0, len(attempts)):
                k = len(attempts) + 1  # attempts already includes this round's earlier entries
                ad = run / ("attempt-%02d" % k); ad.mkdir(parents=True, exist_ok=True)
                rec = {"attempt": k, "dir": str(ad), "reference": crop["name"], "reference_path": crop["path"], "seed": seed, "status": "generating"}
                gpusched.unload_ollama(cfg["ollama_url"], w.log)
                glb, err = None, None
                for gen_try in range(int(cc.get("max_attempts", 2))):
                    params = {"seed": seed, "target_resolution": int(cc.get("default_target_resolution", 1024)), "prefix": "cs/%s_r%03d_a%02d" % (cid, c["revision"], k)}
                    if gen_try: params.update(LOW_MEM)
                    try:
                        cl = srv.start()
                        def st(**kk):
                            w.stage(tid, cid, "ComfyUI: %s" % (kk.get("node_class") or "working"), engine="comfyui", workflow=cc.get("template"), node=kk.get("node"),
                                    progress=kk.get("progress"), model="TRELLIS.2 (MIT, Comfy-Org repackage)", gpu_used_mib=gpusched.vram_used_mib(),
                                    attempt=k, max_attempts=prof["attempts"], reference=crop["name"], seed=seed, profile=prof_name, run_dir=str(run),
                                    best=(max(attempts, key=lambda a: a.get("score") or 0)["attempt"] if any(a.get("score") for a in attempts) else None))
                        g = comfy.run_generation(cl, cc.get("template", "trellis2_image_to_mesh"), crop["path"], params, ad / "comfy", stage=st,
                                                 vram_sampler=gpusched.vram_used_mib, stop_cb=lambda: w.ctl.stop_requested() or w.ctl.cancel_requested(tid), timeout=int(cc.get("generation_timeout_s", 600)),
                                                 on_submit=lambda pid: (db.set(tid, comfy_prompt_id=pid), db.hist(tid, "comfy_prompt", pid)))
                        glb = next((f for f in g["files"] if str(f).lower().endswith(".glb")), None)
                        rec.update(prompt_id=g["prompt_id"], template_sha256=g["template_sha256"], gen_seconds=g["seconds"], peak_vram_mb=g["peak_vram_mb"],
                                   params=params, comfy_files=[pathlib.Path(f).name for f in g["files"]], generation_retries=gen_try)
                        if glb: break
                        err = "workflow produced no GLB"
                    except comfy.Cancelled:
                        if w.ctl.cancel_requested(tid): cancelled = True; err = "cancelled by owner"; break
                        raise
                    except Exception as e:
                        err = repr(e)[:400]; w.log("task %d attempt %d generation try %d failed: %s" % (tid, k, gen_try + 1, err))
                        try: cl.free()
                        except Exception: pass
                        if srv.started_by_us: w.log("restarting own ComfyUI before the retry: %s" % srv.stop()); time.sleep(3)  # hung/broken server (e.g. after sleep)
                rec["raw_glb"] = glb; rec["status"] = "cancelled" if cancelled and not glb else ("generated" if glb else "generation_failed")
                if not glb: rec["failures"] = ["ComfyUI generation failed: %s" % err]
                attempts.append(rec); batch.append(rec); _dump(rec, ad / "attempt.json"); index()
                if cancelled: break
            try: srv.start().free()
            except Exception: pass
            if srv.started_by_us and not cc.get("keep_running"): srv.stop(); time.sleep(2)  # VRAM back for Ollama judging
            for rec in [b for b in batch if b["raw_glb"]]:
                if w.ctl.stop_requested(): break  # a cancel lets already generated meshes finish refinement so nothing is lost
                ad = pathlib.Path(rec["dir"])
                w.stage(tid, cid, "Blender refinement", engine="comfyui", attempt=rec["attempt"], max_attempts=prof["attempts"], run_dir=str(run))
                rr = refine_with_repairs(w, cfg, rec["raw_glb"], ad, "%s_a%02d" % (cid, rec["attempt"]), expected, max_tris, cls, prof["repairs"], tol)
                rep = rr["report"] or {}; l0 = rep.get("lod0") or {}
                rec.update(status="validated" if rr["ok"] else "failed_validation", refined_dir=str(rr["dir"]), repairs=len(rr["history"]) - 1,
                           repair_history=rr["history"], warnings=rr["warnings"], failures=rr.get("failures"), dims_m=l0.get("dims_m"), tris=l0.get("triangles"),
                           dims_rel_err=rep.get("dims_rel_err"), components=(rep.get("components") or {}).get("by_kind"),
                           previews=[str(pathlib.Path(rr["dir"]) / p) for p in rep.get("previews", [])], blend=rep.get("blend"), fbx=rep.get("fbx"), glb=rep.get("glb"))
                if rr["ok"] and (cfg.get("rigging") or {}).get("enabled", False) and cls == "organic" and (c.get("rig_template") or (cfg.get("rigging") or {}).get("template")):
                    try:
                        import character_stage
                        w.stage(tid, cid, "Rigging and animation tests", engine="blender", attempt=rec["attempt"], max_attempts=prof["attempts"], run_dir=str(run))
                        cr = character_stage.run(_wm().run_blender, cfg, _wm().HERE.parent / "blender", rr["dir"], rep.get("tag") or "%s_a%02d" % (cid, rec["attempt"]),
                                                 template=c.get("rig_template") or cfg["rigging"]["template"], log=w.log)
                        rec["character"] = {k: cr.get(k) for k in ("ok", "best_try", "deformation", "clips", "bones", "unresolved", "seconds")}
                        if not cr.get("ok"): rec.setdefault("warnings", []).append("rig/animation unresolved: %s" % json.dumps(cr.get("unresolved"))[:300])
                    except Exception as ex:
                        rec.setdefault("warnings", []).append("character stage error: %r" % ex)
                _dump(rec, ad / "attempt.json"); index()
            judged = [b for b in batch if b.get("previews")]
            for rec in judged:
                w.stage(tid, cid, "reference comparison (Ollama)", engine="comfyui", attempt=rec["attempt"], max_attempts=prof["attempts"], run_dir=str(run))
                j = judge(w, rec["reference_path"], rec["previews"]); rec["judge"] = j; rec["score"] = j.get("score")
                if j.get("duplicate_or_extra_bodies") and rec["status"] == "validated": rec.setdefault("warnings", []).append("judge reports extra bodies/limbs: check")
                if j.get("score"): scores.setdefault(rec["reference"], []).append(j["score"])
                _dump(rec, pathlib.Path(rec["dir"]) / "attempt.json")
            gpusched.unload_ollama(cfg["ollama_url"], w.log); index()
            if cancelled: w.log("task %d: cancelled by owner after %d attempt(s); keeping candidates" % (tid, len(attempts))); break
            if live:
                best = _best(attempts)
                if best: viewer["p"] = _show_in_blender(cfg, pathlib.Path(best["refined_dir"]) / best["blend"], viewer["p"], w.log)
            vb = _best(attempts)
            if vb and (vb.get("score") or 0) >= 5: w.log("task %d: excellent candidate (score 5) at attempt %d; stopping early" % (tid, vb["attempt"])); break
            if vb and (vb.get("score") or 0) >= 4 and len(attempts) >= max(4, prof["attempts"] // 3):
                w.log("task %d: strong candidate (score 4) after %d attempts; stopping early" % (tid, len(attempts))); break
    finally:
        if srv.started_by_us: srv.stop()
        index()
    res = _finish(w, t, c, run, attempts, prof, prof_name, reason, t_start, cls, tol, pool)
    if w.ctl.cancel_requested(tid):  # owner cancelled: keep whatever exists, never delete; a 'failed' outcome becomes 'cancelled' so Retry is offered
        w.ctl.clear_cancel(); db.hist(tid, "owner_cancel", "stopped after %d attempt(s); candidates kept" % len(attempts))
        if (db.get(tid) or {}).get("state") == "failed": db.set(tid, "cancelled", error="cancelled by owner after %d attempt(s)" % len(attempts))
    return res


def _rank_key(a):
    """Best first: judge score, then the main reference view (rank 1 = largest drawing on the sheet, usually the owner's hero art; other
    crops are often colour VARIATIONS), then size error. Size only breaks ties among equally convincing candidates."""
    try: ref_rank = int(str(a.get("reference", "crop_99")).split("_")[1].split(".")[0])
    except Exception: ref_rank = 1
    return (-(a.get("score") or 0), ref_rank, a.get("dims_rel_err") or 9, a["attempt"])


def _best(attempts):
    v = [a for a in attempts if a.get("status") == "validated"]
    return sorted(v, key=_rank_key)[0] if v else None


def _show_in_blender(cfg, blend, prev, log):
    """Live mode: open the current best candidate in ONE visible Blender window the workforce owns (previous one it opened is closed)."""
    try:
        if prev and prev.poll() is None: prev.terminate()
        return subprocess.Popen([cfg["blender_exe"], str(blend)], creationflags=0x00000008 if os.name == "nt" else 0)
    except Exception as e:
        log("live Blender view failed: %r" % e); return prev


def _finish(w, t, c, run, attempts, prof, prof_name, reason, t_start, cls, tol, pool):
    tid, cid, db = t["id"], c["id"], w.db
    dest = w.root / "awaiting_review" / ("%s_r%03d" % (cid, c["revision"]))
    archive_previous(dest); dest.mkdir(parents=True)
    valid = sorted([a for a in attempts if a.get("status") == "validated"], key=_rank_key)
    keep = valid[:1]
    if prof["keep"] > 1 and len(valid) > 1:  # one MEANINGFUL variation: prefer a different reference view, then a different seed
        alt = next((a for a in valid[1:] if a["reference"] != valid[0]["reference"]), valid[1])
        keep.append(alt)
    cands = []
    for i, a in enumerate(keep, start=1):
        cd = dest / ("candidate_%d" % i); shutil.copytree(a["refined_dir"], cd)
        if a.get("raw_glb"): shutil.copy(a["raw_glb"], cd / ("raw_" + pathlib.Path(a["raw_glb"]).name))
        if pathlib.Path(a["reference_path"]).exists(): shutil.copy(a["reference_path"], cd / ("reference_used" + pathlib.Path(a["reference_path"]).suffix))
        cands.append({"name": "candidate_%d" % i, "dir": cd.name, "attempt": a["attempt"], "seed": a["seed"], "reference": a["reference"], "valid": True,
                      "status": "technically_validated", "score": a.get("score"), "judge": a.get("judge"), "warnings": a.get("warnings"), "failures": None,
                      "dims_m": a.get("dims_m"), "tris": a.get("tris"), "previews": [pathlib.Path(p).name for p in a.get("previews", [])],
                      "fbx": a.get("fbx"), "blend": a.get("blend"), "glb": a.get("glb"), "raw_glb": "raw_" + pathlib.Path(a["raw_glb"]).name,
                      "repairs": a.get("repairs"), "comfy": {k: a.get(k) for k in ("prompt_id", "template_sha256", "gen_seconds", "peak_vram_mb")}})
    failed = [a for a in attempts if a.get("status") != "validated"]
    record = {"concept_id": cid, "name": c.get("name"), "revision": c["revision"], "content_hash": c["_hash"], "approval": reason, "disposable": c.get("disposable_test") is True,
              "method": "ComfyUI image-to-3D (TRELLIS.2) + trusted Blender refinement", "status": "awaiting_review" if keep else "failed",
              "method_reason": "organic/complex form that the parametric generators cannot represent; image reference available",
              "profile": prof_name, "budget": prof, "validation_class": cls, "tolerance": tol,
              "generation_attempts": len(attempts), "repair_attempts": sum(a.get("repairs") or 0 for a in attempts),
              "candidates": cands, "failed_attempts": [{"attempt": a["attempt"], "dir": a["dir"], "status": a.get("status"), "failures": a.get("failures"), "score": a.get("score"),
                                                        "previews": a.get("previews"), "raw_glb": a.get("raw_glb")} for a in failed],
              "run_dir": str(run), "attempts_index": str(run / "attempts_index.json"), "reference_crops": [p["path"] for p in pool], "reference_images": c["_images"],
              "production_seconds": round(time.time() - t_start, 1), "rigging": "none: static mesh; rig must be authored separately", "rev_dir": t["rev_dir"],
              "provenance": {"method": "ComfyUI native TRELLIS.2 nodes, pinned workflow", "model": "Comfy-Org/TRELLIS.2 (MIT; base microsoft/TRELLIS.2-4B)", "third_party_assets": [],
                             "license": "model output; see Vault/Workforce.md licence table"},
              "note": "Scores are a preliminary local-model opinion. Not game-ready until reviewed. Awaiting supervisor/owner review; NOT accepted for Unity."}
    _dump(record, dest / "asset_record.json")
    if not keep:
        db.set(tid, "failed", error=("no candidate passed validation after %d attempts; all attempts kept in %s" % (len(attempts), run))[:1500], result={"dir": str(dest), "run": str(run)})
        w.log("task %d FAILED (ComfyUI); %d attempts kept in %s" % (tid, len(attempts), run)); return
    db.set(tid, "awaiting_review", result={"dir": str(dest), "run": str(run)}, error=None)
    w.stage(tid, cid, "awaiting review", dir=str(dest))
    w.log("task %d -> awaiting_review (ComfyUI, %d attempts, best attempt %d score %s)" % (tid, len(attempts), keep[0]["attempt"], keep[0].get("score")))


def process_refine(w, t):
    """Owner 'Repair existing candidate': re-run trusted refinement on an existing raw mesh with chosen options. Never regenerates, never overwrites."""
    tid = t["id"]; db = w.db; db.set(tid, "running", attempts=t["attempts"] + 1)
    p = json.loads(t["payload"] or "{}")
    try:
        cd = pathlib.Path(p["candidate_dir"]); raw = next(cd.glob("raw_*.glb"), None) or (pathlib.Path(p["raw_glb"]) if p.get("raw_glb") else None)
        if not raw or not raw.exists(): raise ValueError("no raw mesh kept for this candidate")
        try: rec = json.loads((cd.parent / "asset_record.json").read_text(encoding="utf-8"))
        except FileNotFoundError: rec = {}  # earlier builds wrote no record for failed runs; the candidate is still repairable
    except Exception as e:
        db.set(tid, "failed", error="cannot repair: %r" % e); return
    dims = p.get("expected_dims"); cls = p.get("validation_class") or rec.get("validation_class") or "organic"
    tol = tuple(rec.get("tolerance") or TOLERANCES.get(cls, TOLERANCES["prop"]))
    k = 1 + len(list((cd / "repairs").glob("repair-*"))) if (cd / "repairs").exists() else 1
    ad = cd / "repairs" / ("repair-%02d" % k); ad.mkdir(parents=True)
    w.stage(tid, t["concept_id"], "repairing existing candidate (Blender)")
    opts_iso = p.get("isolate", "main_subject"); smooth = int(p.get("surface_smooth", 1))
    run_blender = _wm().run_blender; HERE = _wm().HERE
    req = {"source_glb": str(raw), "out_name": "%s_repair%02d" % (t["concept_id"], k), "expected_dims": dims, "max_tris": int(p.get("max_tris", 30000)),
           "isolate": opts_iso, "surface_smooth": smooth, "texture_size": 2048}
    _dump(req, ad / "refine_request.json")
    rc, log = run_blender(w.cfg, HERE.parent / "blender" / "refine.py", [ad / "refine_request.json", ad / "refined"], w.cfg["blender_timeout_s"] * 2)
    try: rep = json.loads((ad / "refined" / "refine_report.json").read_text(encoding="utf-8"))
    except Exception: rep = {"error": log[-400:]}
    _dump({"options": req, "rc": rc, "report_summary": {k2: rep.get(k2) for k2 in ("lod0", "components", "fit", "error")}, "class": cls, "tolerance": tol}, ad / "repair.json")
    if rc != 0 or "error" in rep: db.set(tid, "failed", error="repair refinement failed: %s" % str(rep.get("error"))[:400], result={"dir": str(ad)}); return
    db.set(tid, "awaiting_review", result={"dir": str(ad)}, error=None)
    w.log("task %d: repaired candidate written to %s (original untouched)" % (tid, ad))
