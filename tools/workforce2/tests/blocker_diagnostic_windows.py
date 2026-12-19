"""LAPTOP diagnostic through the INSTALLED Studio's supported API (app/studio_client.py token + HTTP), not by calling the engine directly.
Submits two reprocess jobs of the SAME existing generated mesh (no concept/3D regeneration) via POST /api/jobs/reprocess_source:
  A  default decimator (quadric, vendor/py<XY>)       -> the gate must block exactly the blocker-kind defects refine reports
  B  decimator=fallback (Blender COLLAPSE forced)     -> refine must report blender_collapse; a stalled LOD must appear as a decimation_stalled BLOCKER
Polls GET /api/pipeline_jobs (what the UI shows) and writes reports/blocker-diagnostic.json. Exit 0 only if every expectation holds.
    python tests/blocker_diagnostic_windows.py <source.glb> [--category major_creature] [--asset-id CS-0010-DIAG] [--timeout 2400]"""
import argparse, json, pathlib, sys, time
WF = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(WF / "app"))
import studio_client as sc
BLOCKER_KINDS = {"decimation_stalled", "uv_coverage_low"}
ap = argparse.ArgumentParser(); ap.add_argument("source"); ap.add_argument("--category", default="major_creature"); ap.add_argument("--asset-id", default="CS-0010-DIAG"); ap.add_argument("--timeout", type=int, default=2400)
a = ap.parse_args(); out = WF / "reports" / "blocker-diagnostic.json"
R = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "source_glb": a.source, "api": sc.BASE, "running_studio": json.loads((WF / "reports" / "studio-startup.json").read_text(encoding="utf-8")).get("version"), "runs": {}}
def save(): out.write_text(json.dumps(R, indent=1), encoding="utf-8")
for mode in ("quadric", "fallback"):
    body = {"source_glb": a.source, "category": a.category, "asset_id": "%s-%s" % (a.asset_id, mode), "brief": "Diagnostic reprocess (%s decimator) of an existing generated mesh" % mode}
    if mode == "fallback": body["decimator"] = "fallback"
    run = R["runs"][mode] = {"submit": sc.call("/api/jobs/reprocess_source", body)}; jid = run["submit"]["job_id"]; save(); print(mode, "submitted", jid, flush=True)
    t0 = time.time(); j = None
    while time.time() - t0 < a.timeout:
        j = next((x for x in sc.call("/api/pipeline_jobs")["jobs"] if x.get("job_id") == jid), None)
        if j and j["state"] in ("completed", "failed"): break
        time.sleep(15)
    run["seconds"] = round(time.time() - t0); run["api_view"] = j; jd = pathlib.Path(run["submit"]["dir"]); job = json.loads((jd / "job.json").read_text(encoding="utf-8"))
    rf = next(s for s in job["stages"] if s["name"] == "refine"); rep = {}
    if isinstance(rf.get("outputs"), dict) and rf["outputs"].get("dir"):
        try: rep = json.loads((pathlib.Path(rf["outputs"]["dir"]) / "refine_report.json").read_text(encoding="utf-8"))
        except Exception as e: rep = {"error": repr(e)}
    defects = rep.get("defects") or []; v = (j or {}).get("verdict") or {}
    blk_def = sorted({d["kind"] for d in defects if d["kind"] in BLOCKER_KINDS}); blk_seen = sorted({k for k in BLOCKER_KINDS for b in v.get("blockers", []) if k in b})
    run.update(decimator=rep.get("decimator"), lod_tris=rf.get("outputs", {}).get("lod_tris") if isinstance(rf.get("outputs"), dict) else None,
               lod_targets=[l.get("target_triangles") for l in rep.get("lods", [])], uv_coverage=[l.get("uv_coverage") for l in rep.get("lods", [])],
               defects=defects, blocker_defects_reported_by_refine=blk_def, blockers_shown_by_studio=blk_seen, verdict=v, state=(j or {}).get("state"),
               reused_not_regenerated=[s["name"] for s in job["stages"] if s.get("outputs", {}) and isinstance(s.get("outputs"), dict) and (s["outputs"].get("reused") or "reused" in str(s["outputs"].get("source", "")))])
    exp = {"refine ran (stage done)": rf["status"] == "done", "concept/generate3d reused, not re-run": "generate3d" in run["reused_not_regenerated"],
           "Studio API shows every blocker-kind defect as a blocker": blk_def == blk_seen, "technical QA passed only if no blocker defects": v.get("technical_qa_passed") == (not blk_def)}
    if mode == "quadric": exp["quadric decimator used"] = str(rep.get("decimator", "")).startswith("quadric")
    else:
        exp["fallback decimator used"] = rep.get("decimator") == "blender_collapse"
        exp["fallback stall is a blocker (decimation_stalled shown)"] = "decimation_stalled" in blk_seen
    run["expectations"] = exp; run["pass"] = all(exp.values()); save(); print(mode, "PASS" if run["pass"] else "FAIL", json.dumps(exp), flush=True)
R["all_pass"] = all(r["pass"] for r in R["runs"].values()); R["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S"); save(); print("ALL PASS" if R["all_pass"] else "SOME FAILED"); sys.exit(0 if R["all_pass"] else 1)
