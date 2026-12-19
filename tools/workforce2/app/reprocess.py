"""Reprocess an existing attempt WITHOUT regenerating: reruns blender/refine.py on the preserved source GLB with the original request,
into a NEW versioned folder refined-p<N> (earlier results are never overwritten). CLI:
  reprocess.py ATTEMPT_DIR [--texture-size N] [--blender EXE] [--override key=json ...]   (no --blender: run refine.py with the current python/bpy)"""
import argparse, json, pathlib, subprocess, sys, time

WF = pathlib.Path(__file__).resolve().parent.parent
PROCESSING_VERSION = "refine-2026.12.19-p1"   # bump when refine.py behaviour changes; assets with an older stamp need reprocessing


def next_dir(att):
    n = 1
    while (att / ("refined-p%d" % n)).exists(): n += 1
    return att / ("refined-p%d" % n)


def reprocess(att, texture_size=None, blender=None, overrides=None, source_override=None):
    att = pathlib.Path(att); req = json.loads((att / "refine_request.json").read_text(encoding="utf-8"))
    src = pathlib.Path(source_override or req["source_glb"])
    if not src.exists(): src = next((att / "comfy").glob("*.glb"), None) or src
    if not src.exists(): raise FileNotFoundError("source geometry missing: %s (nothing to reprocess; regeneration required)" % req["source_glb"])
    req["source_glb"] = str(src)
    if texture_size: req["texture_size"] = int(texture_size)
    for k, v in (overrides or {}).items(): req[k] = v
    out = next_dir(att); out.mkdir(parents=True)
    (out / "reprocess_request.json").write_text(json.dumps(req, indent=1), encoding="utf-8")
    script = str(WF / "blender" / "refine.py"); t = time.time()
    cmd = ([blender, "-b", "--factory-startup", "--python", script, "--"] if blender else [sys.executable, script, "--"]) + [str(out / "reprocess_request.json"), str(out)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    rep_p = out / "refine_report.json"; rep = json.loads(rep_p.read_text(encoding="utf-8")) if rep_p.exists() else {"error": p.stderr[-1500:]}
    rec = {"attempt": str(att), "out": str(out), "processing_version": PROCESSING_VERSION, "seconds": round(time.time() - t, 1), "exit": p.returncode,
           "source_glb": str(src), "regenerated": False, "defects": rep.get("defects", []), "blend_state": rep.get("blend_state"),
           "lods": [{"tris": rep.get("lod0", {}).get("triangles")}] + [{"tris": l.get("triangles"), "target": l.get("target_triangles"), "uv_coverage": l.get("uv_coverage")} for l in rep.get("lods", [])]}
    (out / "reprocess.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    hist = att / "processing_history.json"; H = json.loads(hist.read_text(encoding="utf-8")) if hist.exists() else []
    H.append({k: rec[k] for k in ("out", "processing_version", "seconds", "exit", "regenerated")} | {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "defects": [d["kind"] for d in rec["defects"]]})
    hist.write_text(json.dumps(H, indent=1), encoding="utf-8"); return rec


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("attempt"); a.add_argument("--texture-size", type=int); a.add_argument("--blender"); a.add_argument("--source"); a.add_argument("--override", action="append", default=[])
    x = a.parse_args(); ov = {k: json.loads(v) for k, v in (o.split("=", 1) for o in x.override)}
    print("REPROCESS_JSON", json.dumps(reprocess(x.attempt, x.texture_size, x.blender, ov, x.source)))
