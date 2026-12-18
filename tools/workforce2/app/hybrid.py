"""Hybrid production router + Method A (modify an existing library asset). Deterministic; no LLM involved in choosing code to run.
  python hybrid.py --lib <production-library> --blender <exe> --req request.json --out <dir> [--variants 3]
request: {id, revision, query_tags:[..], target_dims:[x,y,z] (Blender Z-up, m), max_triangles, style:{tint:[r,g,b,a]|null, corrode:0..1}}
Method choice is recorded with reasons in method_decision.json. Methods: A modify existing | B kitbash (not implemented) | C parametric Blender (existing worker) |
D image-to-3D (not available in this build; see docs) | E hybrid | F escalate to Claude/owner."""
import json, sys, subprocess, pathlib, hashlib, argparse, random, time

HERE = pathlib.Path(__file__).resolve().parent

def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()

def score(asset, req):
    """Lower is better. Returns (score, reasons) or None if unusable."""
    if asset.get("kind") != "model" or not asset.get("inspected") or not asset.get("dimensions_m"): return None
    lic = asset["license"]
    if not (lic.get("commercial") and lic.get("modification")): return None
    tags = {t.lower() for t in asset.get("tags", []) + asset.get("categories", []) + asset["name"].lower().split()}
    want = {t.lower() for t in req.get("query_tags", [])}
    overlap = len(tags & want)
    if want and overlap == 0: return None
    d = asset["dimensions_m"]; t = req["target_dims"]
    ratios = [t[i] / d[i] for i in range(3)]
    spread = max(ratios) / min(ratios)             # non-uniformity needed
    mean = sum(ratios) / 3
    if not (0.25 <= mean <= 4.0): return None
    if asset.get("poly_count", 0) * min(mean, 1) ** 0 > req.get("max_triangles", 50000) * 4: return None   # decimation can only do so much
    if asset.get("has_armature") and spread > 1.15: return None                                          # protect rigs
    return (spread - 1) * 2 + abs(mean - 1) * 0.5 - overlap * 0.5, "tag overlap=%d, needed scale ratios=%s, non-uniformity=%.2f" % (overlap, [round(r, 2) for r in ratios], spread)

def route(lib, req):
    reg = json.loads((lib / "registry.json").read_text())["assets"]
    cands = []
    for k, a in reg.items():
        s = score(a, req)
        if s: cands.append((s[0], k, s[1]))
    cands.sort()
    if cands:
        return {"method": "A", "why": "library asset fits target dimensions with acceptable scaling; reuse beats generating from scratch", "asset": cands[0][1], "detail": cands[0][2], "alternatives": [c[1] for c in cands[1:4]]}
    return {"method": "C", "why": "no inspected, commercially-usable library asset matches the tags/dimensions; use the parametric generator (existing worker) if the family is supported, otherwise F escalate", "asset": None}

def run_blender(exe, script, args, timeout=300):
    import os
    t = time.time()
    p = subprocess.run([exe, "--background", "--factory-startup", "--python", str(script), "--"] + [str(a) for a in args], capture_output=True, text=True, timeout=timeout, creationflags=(0x08000000 if os.name == "nt" else 0))
    return p.returncode, p.stdout[-2000:], time.time() - t

def method_a(lib, exe, req, asset_key, out, variants):
    reg = json.loads((lib / "registry.json").read_text())["assets"]; a = reg[asset_key]
    gl = [f for f in (lib / a["original_dir"]).iterdir() if f.suffix == ".gltf"][0]
    results = []
    for v in range(variants):
        rnd = random.Random(f"{req['id']}-{req.get('revision', 1)}-{v}")       # separate deterministic seed per candidate
        ops = [{"op": "rescale_to_dims", "dims": req["target_dims"]}] if not a.get("has_armature") else [{"op": "uniform_scale", "factor": sum(req["target_dims"][i] / a["dimensions_m"][i] for i in range(3)) / 3}]
        st = req.get("style", {})
        if st.get("tint") or st.get("corrode"):
            base = st.get("tint") or [0.35, 0.16, 0.06, 1.0]
            jit = [min(1, max(0, c + rnd.uniform(-0.08, 0.08))) for c in base[:3]] + [1.0]
            ops.append({"op": "tint_material", "rgba": jit, "strength": round(rnd.uniform(0.15, 0.5), 3)})
            if st.get("corrode"): ops.append({"op": "corrode", "amount": round(min(1, st["corrode"] * rnd.uniform(0.6, 1.2)), 3)})
        poly = a.get("poly_count", 0)
        if poly > req.get("max_triangles", 50000): ops.append({"op": "decimate", "ratio": round(max(0.05, req["max_triangles"] / poly * 0.9), 3)})
        vd = out / f"candidate_{v + 1}"; vd.mkdir(parents=True, exist_ok=True)
        (vd / "request.json").write_text(json.dumps({"source_gltf": str(gl), "ops": ops, "out_name": f"{req['id']}_c{v + 1}"}))
        rc, so, sec = run_blender(exe, HERE.parent / "blender" / "modify.py", [vd / "request.json", vd])
        rep = json.loads((vd / "modify_report.json").read_text()) if (vd / "modify_report.json").exists() else None
        fbx = vd / f"{req['id']}_c{v + 1}.fbx"; val = None
        if rep and fbx.exists():
            (vd / "validation_request.json").write_text(json.dumps({"file": str(fbx), "expected_dims": req["target_dims"], "dim_tolerance": 0.1, "max_tris": req.get("max_triangles", 50000), "min_tris": 4, "require_materials": True}))
            vrc, vso, _ = run_blender(exe, HERE.parent / "blender" / "validate.py", [vd / "validation_request.json", vd / "validation.json"])
            val = json.loads((vd / "validation.json").read_text()) if (vd / "validation.json").exists() else None
        prov = {"method": "A", "source_asset": asset_key, "source_url": a["url"], "source_license": a["license"]["spdx"], "source_creator": a["creator"], "source_files_sha256": a["files"], "ops": ops, "seed": f"{req['id']}-{req.get('revision', 1)}-{v}", "derivative_of_unchanged_original": True}
        (vd / "provenance.json").write_text(json.dumps(prov, indent=1))
        results.append({"candidate": v + 1, "rc": rc, "seconds": round(sec, 1), "report": rep, "validation_ok": bool(val and val.get("ok")), "failed_checks": [c["name"] for c in (val or {}).get("checks", []) if not c["ok"]]})
    return results

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--lib"); ap.add_argument("--blender"); ap.add_argument("--req"); ap.add_argument("--out"); ap.add_argument("--variants", type=int, default=3); a = ap.parse_args()
    lib = pathlib.Path(a.lib); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); req = json.load(open(a.req))
    d = route(lib, req); (out / "method_decision.json").write_text(json.dumps(d, indent=1)); print("METHOD", d["method"], d.get("asset"), "-", d["why"])
    if d["method"] == "A":
        res = method_a(lib, a.blender, req, d["asset"], out, a.variants); (out / "candidates.json").write_text(json.dumps(res, indent=1))
        for r in res: print("CANDIDATE", r["candidate"], "valid=", r["validation_ok"], r["report"] and r["report"]["dims_m"], r["report"] and r["report"]["triangles"], r["failed_checks"], "%.1fs" % r["seconds"])
if __name__ == "__main__": main()
