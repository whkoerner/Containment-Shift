"""ComfyUI production path for the Asset Studio worker. Uses the SAME SQLite queue/task rows as every other method (no second queue).
Order per variant: interpret (Ollama, done by caller) -> unload workforce-owned Ollama models -> ComfyUI (pinned trusted workflow) -> save ->
/free + optional server stop -> trusted Blender refine -> validate -> record. Models never write code; they only choose among the allowed parameters."""
import json, os, pathlib, shutil, sys, time
import comfy, gpusched

LOW_MEM = {"steps_shape": 12, "steps_structure": 8, "remesh_resolution": 512, "decimate_faces": 120000}  # verified lower-memory fallback (attempt 2)


def comfy_available(cfg, c):
    cc = cfg.get("comfyui") or {}
    return bool(cc.get("enabled")) and bool(c.get("_images")) and comfy.ComfyServer(cc).installed()


def stale_cancel(cfg, t, log):
    """Interrupted-job recovery: a previous run left a ComfyUI prompt id on this task; cancel it if the server is still ours and alive."""
    pid = t.get("comfy_prompt_id")
    if not pid: return
    try:
        cl = comfy.Comfy("http://127.0.0.1:%d" % int((cfg.get("comfyui") or {}).get("port", 8188)))
        if cl.alive(): cl.cancel(pid); log("recovery: cancelled stale ComfyUI prompt %s" % pid)
    except Exception as e: log("recovery: stale prompt check failed: %r" % e)


def process_comfy(w, t, c, out, reason, t_start, expected, max_tris, n_var):
    wm = sys.modules.get("worker") or sys.modules["__main__"]; run_blender, HERE = wm.run_blender, wm.HERE  # same module the worker runs from (no second copy)
    tid, cid, cfg, db = t["id"], c["id"], w.cfg, w.db
    cc = cfg.get("comfyui") or {}; tol = float(cc.get("dim_tolerance_rel", 0.25)); max_att = int(cc.get("max_attempts", 2))
    ref = (c.get("comfy_reference") and str(c["comfy_reference"])) or c["_images"][0]
    stale_cancel(cfg, t, w.log)
    dest = w.root / "awaiting_review" / ("%s_r%03d" % (cid, c["revision"]))
    if dest.exists(): shutil.rmtree(dest)
    dest.mkdir(parents=True)
    srv = comfy.ComfyServer(cc, w.log); cands, evidence = [], []
    try:
        for v in range(1, n_var + 1):
            if not w.ctl.gate(): break
            seed = int(c.get("seed", 56)) + (v - 1) * 17
            vd = out / ("comfy-cand-%d" % v); vd.mkdir(parents=True, exist_ok=True)
            w.stage(tid, cid, "unloading language models for the GPU", engine="comfyui", variant=v, of=n_var)
            gpusched.unload_ollama(cfg["ollama_url"], w.log); time.sleep(2)
            glb, gen, params, err = None, None, None, None
            for att in range(max_att):
                params = {"seed": seed, "target_resolution": int(cc.get("default_target_resolution", 1024)), "prefix": "cs/%s_r%03d_v%d" % (cid, c["revision"], v)}
                if att: params.update(LOW_MEM)
                try:
                    cl = srv.start()
                    def st(**k):
                        w.stage(tid, cid, "ComfyUI: %s" % (k.get("node_class") or "working"), engine="comfyui", variant=v, of=n_var, workflow=cc.get("template"),
                                node=k.get("node"), progress=k.get("progress"), model="TRELLIS.2 (MIT, Comfy-Org repackage)", gpu_used_mib=gpusched.vram_used_mib(), attempt=att + 1)
                    gen = comfy.run_generation(cl, cc.get("template", "trellis2_image_to_mesh"), ref, params, vd / "comfy", stage=st, vram_sampler=gpusched.vram_used_mib,
                                               stop_cb=lambda: w.ctl.stop_requested(), on_submit=lambda pid: (db.set(tid, comfy_prompt_id=pid), db.hist(tid, "comfy_prompt", pid)))
                    glb = next((f for f in gen["files"] if str(f).lower().endswith(".glb")), None)
                    if glb: break
                    err = "workflow produced no GLB"
                except comfy.Cancelled: raise
                except Exception as e:
                    err = repr(e)[:400]; w.log("task %d ComfyUI attempt %d failed: %s" % (tid, att + 1, err))
                    try: cl.free()
                    except Exception: pass
            try: cl.free()
            except Exception: pass
            if not glb:
                evidence.append({"variant": v, "failures": ["ComfyUI generation failed: %s" % err]}); cands.append({"name": "candidate_%d" % v, "valid": False, "failures": [err], "seed": seed}); continue
            if srv.started_by_us and not cc.get("keep_running"): srv.stop(); time.sleep(2)  # VRAM back to Blender/Ollama
            w.stage(tid, cid, "Blender refinement", engine="comfyui", variant=v, of=n_var)
            req = {"source_glb": str(glb), "out_name": "%s_v%d" % (cid, v), "expected_dims": expected, "max_tris": max_tris, "texture_size": int(cc.get("texture_size", 2048))}
            json.dump(req, open(vd / "refine_request.json", "w"))
            rc, log = run_blender(cfg, HERE.parent / "blender" / "refine.py", [vd / "refine_request.json", vd / "refined"], cfg["blender_timeout_s"] * 2)
            rp = vd / "refined" / "refine_report.json"; fails = []
            if rc != 0 or not rp.exists() or "error" in json.load(open(rp)): fails.append("Blender refinement failed rc=%s: %s" % (rc, log[-300:])); rep = {}
            else:
                rep = json.load(open(rp)); l0 = rep["lod0"]; ig = l0["integrity"]
                if ig["non_manifold_edges"]: fails.append("non-manifold edges: %d" % ig["non_manifold_edges"])
                if ig["components"] > 1: fails.append("%d disconnected components" % ig["components"])
                if l0["triangles"] > max_tris: fails.append("triangles %d > %d" % (l0["triangles"], max_tris))
                if expected:
                    rel = max(abs(l0["dims_m"][i] - expected[i]) / expected[i] for i in range(3))
                    if rel > tol: fails.append("dimensions %s vs expected %s (rel err %.2f > %.2f)" % (l0["dims_m"], expected, rel, tol))
            cd = dest / ("candidate_%d" % v)
            if (vd / "refined").exists(): shutil.copytree(vd / "refined", cd, dirs_exist_ok=True)
            for f in gen["files"]:
                if str(f).lower().endswith(".png") and cd.exists(): shutil.copy(f, cd / ("comfy_" + pathlib.Path(f).name))
            cands.append({"name": "candidate_%d" % v, "dir": "candidate_%d" % v, "seed": seed, "valid": not fails, "failures": fails or None, "dims_m": (rep.get("lod0") or {}).get("dims_m"),
                          "tris": (rep.get("lod0") or {}).get("triangles"), "previews": rep.get("previews", []), "fbx": rep.get("fbx"), "blend": rep.get("blend"), "glb": rep.get("glb"),
                          "comfy": {k: gen[k] for k in ("prompt_id", "template_sha256", "seconds", "peak_vram_mb")}, "params": params})
            evidence.append({"variant": v, "failures": fails, "gen_seconds": gen["seconds"], "peak_vram_mb": gen["peak_vram_mb"]})
            w.log("task %d comfy candidate %d: %s" % (tid, v, "valid" if not fails else fails[:2]))
    finally:
        if srv.started_by_us: srv.stop()
    json.dump(evidence, open(out / "production_history.json", "w"), indent=1)
    valid = [x for x in cands if x["valid"]]
    if not valid:
        db.set(tid, "failed", error="; ".join(f for e in evidence for f in e["failures"])[:1500], result={"evidence": str(out / "production_history.json")}); return
    first = valid[0]; comparison = None
    pv = first.get("previews") or []
    if pv: comparison = w.compare(c, dest / first["dir"] / pv[0])
    record = {"concept_id": cid, "name": c.get("name"), "revision": c["revision"], "content_hash": c["_hash"], "approval": reason, "disposable": c.get("disposable_test") is True,
              "method": "ComfyUI image-to-3D (TRELLIS.2) + trusted Blender refinement", "candidates": cands, "reference_comparison": comparison, "reference_images": c["_images"],
              "production_seconds": round(time.time() - t_start, 1), "rigging": "none: static mesh; rig must be authored separately", "rev_dir": t["rev_dir"],
              "provenance": {"method": "ComfyUI native TRELLIS.2 nodes, pinned workflow", "model": "Comfy-Org/TRELLIS.2 (MIT; base microsoft/TRELLIS.2-4B)", "third_party_assets": [], "license": "model output; see Vault/Workforce.md licence table"},
              "files": sorted(p.name for p in dest.iterdir()), "note": "Image-model output is preliminary: not game-ready until reviewed. Awaiting supervisor/owner review; NOT accepted for Unity."}
    json.dump(record, open(dest / "asset_record.json", "w"), indent=1)
    db.set(tid, "awaiting_review", result={"dir": str(dest)}, error=None)
    w.stage(tid, cid, "awaiting review", dir=str(dest)); w.log("task %d -> awaiting_review (ComfyUI, %d valid of %d)" % (tid, len(valid), len(cands)))
