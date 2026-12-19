"""Production stage for skinned characters: auto-rig + deformation tests + clips + LOD skeleton transfer + optimization report, with bounded automatic retries.
Called by the production worker after a refined candidate validates (comfy_worker.process_comfy). Same code path the Studio queue uses; no manual steps.
Never raises into the worker: failures are recorded in character_report.json and returned so the candidate is presented WITH its unresolved rig/animation failures."""
import json, pathlib, time

TRIES = [{"name": "default"}, {"name": "tight_blend", "blend_scale": 0.7}, {"name": "wide_blend", "blend_scale": 1.4}]


def _score(rep):
    d = rep.get("deformation_summary") or {}; c = rep.get("clips_summary") or {}
    return (d.get("passed", 0) + c.get("passed", 0) * 3, -len(d.get("failed", [])))


def run(run_blender, cfg, blender_dir, refined_dir, tag, template="humanoid", clips="all", log=print, stage=lambda *a, **k: None, max_tries=3):
    rd = pathlib.Path(refined_dir); out = rd / "character"; out.mkdir(exist_ok=True); t0 = time.time()
    lods = [str(p) for p in sorted(rd.glob(tag + "_LOD[1-9].glb"))]
    res = {"ok": False, "tag": tag, "template": template, "tries": [], "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    best = None
    for i, t in enumerate(TRIES[:max_tries]):
        td = out / ("try%d_%s" % (i, t["name"])); td.mkdir(exist_ok=True)
        req = {"source": str(rd / (tag + ".glb")), "out_name": tag + "_rigged", "template": template, "clips": clips, "preview": i == 0, "lods": lods, "blend_scale": t.get("blend_scale", 1.0)}
        (td / "rig_request.json").write_text(json.dumps(req, indent=1), encoding="utf-8")
        stage("rigging try %d (%s)" % (i + 1, t["name"]))
        t1 = time.time(); rc, lg = run_blender(cfg, pathlib.Path(blender_dir) / "rig.py", [td / "rig_request.json", td], cfg["blender_timeout_s"] * 2)
        (td / "rig.log").write_text(lg, encoding="utf-8", errors="replace")
        rec = {"try": i, "options": t, "rc": rc, "seconds": round(time.time() - t1, 1), "dir": td.name}
        try:
            rep = json.loads((td / "rig_report.json").read_text(encoding="utf-8")); rec.update(deformation=rep["deformation_summary"], clips=rep["clips_summary"], bones=rep["skeleton"]["bones"], lod_rigs=rep.get("lod_rigs"), warnings=rep.get("warnings"))
            rec["score"] = _score(rep)
            if best is None or rec["score"] > best[0]["score"]: best = (rec, rep, td)
            full = rec["deformation"]["failed"] == [] and rec["clips"]["failed"] == []
            res["tries"].append(rec)
            if full: break
        except Exception as e:
            rec["error"] = "no rig_report.json: %r; log tail: %s" % (e, lg[-300:]); res["tries"].append(rec)
    if best:
        rec, rep, td = best; res.update(best_try=rec["try"], ok=not rec["deformation"]["failed"] and not rec["clips"]["failed"], deformation=rec["deformation"], clips=rec["clips"], bones=rec["bones"], best_dir=td.name)
        res["unresolved"] = {"deformation_failed": rec["deformation"]["failed"], "clips_failed": rec["clips"]["failed"]}
    else:
        res["unresolved"] = {"error": "rigging produced no report on any try"}
    res["seconds"] = round(time.time() - t0, 1); res["execution"] = "local worker process (the machine this application runs on)"
    (out / "character_report.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return res
