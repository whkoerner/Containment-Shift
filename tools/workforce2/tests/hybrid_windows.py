"""Real-hardware hybrid acceptance (Method A on real Poly Haven originals, real Blender). Writes reports\\hybrid-acceptance.json. stdlib only."""
import json, subprocess, sys, pathlib, time
root = pathlib.Path(__file__).resolve().parents[1]; lib = root / "production-library"; exe = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
tests = [
 {"id": "HYB-DRUM", "revision": 1, "query_tags": ["barrel"], "target_dims": [0.7, 0.7, 1.0], "max_triangles": 5000, "style": {"tint": [0.35, 0.16, 0.06, 1.0], "corrode": 0.6}},
 {"id": "HYB-CABINET", "revision": 1, "query_tags": ["utility", "electrical", "box"], "target_dims": [0.6, 0.5, 1.3], "max_triangles": 6000, "style": {"corrode": 0.3}},
 {"id": "HYB-TROLLEY", "revision": 1, "query_tags": ["cart", "hand", "truck", "dolly"], "target_dims": [0.65, 0.75, 1.5], "max_triangles": 10000, "style": {}},
 {"id": "HYB-NOMATCH", "revision": 1, "query_tags": ["dragon"], "target_dims": [1, 1, 1], "max_triangles": 5000, "style": {}},
]
res = []
for t in tests:
    od = root / "production-hybrid-test" / t["id"]; od.mkdir(parents=True, exist_ok=True); rp = od / "request.json"; rp.write_text(json.dumps(t))
    t0 = time.time(); p = subprocess.run([sys.executable, str(root / "app" / "hybrid.py"), "--lib", str(lib), "--blender", exe, "--req", str(rp), "--out", str(od), "--variants", "3"], capture_output=True, text=True, timeout=900)
    dec = json.loads((od / "method_decision.json").read_text()); cands = json.loads((od / "candidates.json").read_text()) if (od / "candidates.json").exists() else []
    res.append({"id": t["id"], "method": dec["method"], "asset": dec.get("asset"), "why": dec["why"], "seconds": round(time.time() - t0, 1), "candidates": [{"n": c["candidate"], "valid": c["validation_ok"], "dims": c["report"] and c["report"]["dims_m"], "tris": c["report"] and c["report"]["triangles"], "failed": c["failed_checks"]} for c in cands], "stdout": p.stdout[-600:], "stderr": p.stderr[-300:]})
    print(res[-1]["id"], res[-1]["method"], res[-1]["asset"], [c["valid"] for c in res[-1]["candidates"]])
(root / "reports" / "hybrid-acceptance.json").write_text(json.dumps(res, indent=1))
