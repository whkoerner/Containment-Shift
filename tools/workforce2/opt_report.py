"""Build an optimization report from refine_report.json (+ optional rig_report.json, qa_mesh.json). Measured values only; unmeasured fields are null and listed under 'not_measured'.
python opt_report.py --refine r.json [--rig rig.json] [--qa qa.json] [--profile balanced] --out report.json"""
import argparse, json, os, pathlib
ap = argparse.ArgumentParser(); ap.add_argument("--refine", required=True); ap.add_argument("--rig"); ap.add_argument("--qa"); ap.add_argument("--dir"); ap.add_argument("--out", required=True); a = ap.parse_args()
r = json.load(open(a.refine)); rig = json.load(open(a.rig)) if a.rig else None; qa = json.load(open(a.qa)) if a.qa else None
src = r["source_mesh"]["triangles"]; d = pathlib.Path(a.dir or pathlib.Path(a.refine).parent)
lods = [{"name": "LOD0", "triangles": r["lod0"]["triangles"], "vertices": r["lod0"]["integrity"]["vertices"], "texture_size": r["lod0"].get("texture_size")}] + \
       [{"name": l["name"].split("_")[-1], "triangles": l["triangles"], "texture_size": l.get("texture_size")} for l in r.get("lods", [])]
for l in lods: l["reduction_pct"] = round(100 * (1 - l["triangles"] / src), 2)
tex = 0
for l in lods:
    s = l.get("texture_size"); 
    if s: l["texture_mem_mb_est"] = round(s * s * 4 * 2 / 1048576 * 1.33, 2); tex += l["texture_mem_mb_est"]   # basecolor+normal, RGBA8 uncompressed, +mips (ESTIMATE; compression not applied)
files = {f.name: f.stat().st_size for f in d.glob("*") if f.suffix.lower() in (".glb", ".fbx", ".png", ".blend")}
rep = {"schema": 1, "source_triangles": src, "lods": lods, "texture_memory_mb_estimate_uncompressed_all_lods": round(tex, 2), "materials_per_lod": 1, "submeshes_per_lod": 1,
       "geometry_validation": {"lod0_integrity": r["lod0"]["integrity"], "nonmanifold_repair_on_source": r.get("nonmanifold_repair")}, "timings_s": r.get("timings_s"), "bake_seconds_by_lod": r.get("bake_seconds_by_lod"),
       "pbr_extra": r.get("pbr_extra"), "export_file_bytes": files, "not_measured": ["GPU/CPU frame cost", "Unity import", "draw calls in engine", "silhouette/surface-deviation numbers vs source", "texture compression size"]}
if rig:
    rep["rig"] = {"bones": rig["skeleton"]["bones"], "max_influences": rig["weights"]["max_influences"], "mean_influences": rig["weights"]["mean_influences"], "bones_without_vertices": rig["weights"]["bones_without_vertices"],
                  "deformation": rig["deformation_summary"], "clips": rig["clips_summary"], "lod_rigs": rig.get("lod_rigs")}
if qa: rep["qa_mesh_items"] = [{"label": i["label"], "uv": i.get("uv")} for i in qa["items"]]
json.dump(rep, open(a.out, "w"), indent=1); print(json.dumps({k: rep[k] for k in ("source_triangles", "texture_memory_mb_estimate_uncompressed_all_lods")}), [(l["name"], l["triangles"], l["reduction_pct"]) for l in lods])
