"""Kit/room optimization report from kit_manifest.json + assembly_summary.json (pure data; no Blender). Measured counts only.
python room_budget.py <kit_manifest.json> <assembly_summary.json> <out.json>
Budgets from profiles/optimization_profiles.json. Reports per-piece LOD0 triangles vs category budget, material/submesh counts,
instancing reuse (placements per unique mesh), draw-call estimate with and without instancing, and per-variant totals."""
import json, sys, pathlib
P = json.load(open(pathlib.Path(__file__).parent / "profiles" / "optimization_profiles.json"))["categories"]
CAT = {"wall": "modular_wall", "floor": "modular_wall", "ceiling": "modular_wall", "corner": "modular_wall", "door": "medium_prop", "pipe": "medium_prop", "vent": "medium_prop",
       "valve": "small_prop", "light": "small_prop", "sign": "small_prop", "cabinet": "medium_prop", "station": "medium_prop", "rack": "medium_prop", "chamber": "large_machinery", "debris": "medium_prop"}
def cat_of(name, kind):
    for k, v in CAT.items():
        if k in name or k == kind: return v
    return "medium_prop"
man = json.load(open(sys.argv[1])); asm = json.load(open(sys.argv[2])); rows = []; per = {}
for n, p in man["pieces"].items():
    tris = sum(x["triangles"] for x in p["parts"] if x["role"] != "collider"); c = cat_of(n, p.get("kind", "")); b = P[c]["lod_tris"][0]
    per[n] = {"category": c, "lod0_tris": tris, "budget_lod0": b, "within_budget": tris <= b, "materials": p["material_count"], "static_materials": p.get("static_material_count"), "parts": len(p["parts"]), "lods": p.get("lods")}
over = {n: r for n, r in per.items() if not r["within_budget"]}
var = {}
for v, a in asm.items():
    pp = a["per_piece"]; unique = len(pp); placements = sum(pp.values())
    mats = set(); [mats.update(man["pieces"][n].get("static_materials") or []) for n in pp]
    var[v] = {"placements": placements, "unique_meshes": unique, "reuse_ratio": round(placements / unique, 2), "triangles_total": a["triangles"], "objects": a["objects"], "colliders": a["colliders"],
              "shared_materials": len(mats), "draw_calls_naive_est": a["objects"], "draw_calls_instanced_est": unique * 1 + sum(1 for n in pp if len(man["pieces"][n]["parts"]) > 1) * 0 + (a["objects"] - placements),
              "note": "ESTIMATES from counts (no Unity measurement): instanced = one call per unique static mesh + non-instanced separate parts"}
json.dump({"schema": 1, "per_piece": per, "pieces_over_budget": over, "variants": var, "evidence_type": "static data analysis of kit_manifest/assembly_summary; no Unity, no render timing"}, open(sys.argv[3], "w"), indent=1)
print("pieces", len(per), "over budget", list(over)); [print(v, d["placements"], d["unique_meshes"], d["triangles_total"], d["draw_calls_naive_est"], d["draw_calls_instanced_est"]) for v, d in var.items()]
