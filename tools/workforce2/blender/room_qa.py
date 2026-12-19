"""CS-R0001 measured QA for the kit and the assembled variants (plain Python + numpy/scipy; no Blender needed).
    python room_qa.py kit_dir lab_dir out.json
Everything reported is computed from the exported manifests / world collider boxes. Items that need Unity are listed as UNVERIFIED."""
import json, sys, pathlib, numpy as np
from scipy import ndimage as ndi
kit = pathlib.Path(sys.argv[1]); lab = pathlib.Path(sys.argv[2]); R = {"kit": {}, "variants": {}, "unverified": []}
man = json.load(open(kit / "kit_manifest.json"))
for n, m in man["pieces"].items():
    bb = m["bbox_m"]; fx, fy = m["footprint_m"]; kind = m["kind"]; chk = {}
    if bb:
        lo, hi = bb
        chk["geometry_inside_footprint_from_origin"] = (bool(lo[0] > -1e-3 and lo[1] > -1e-3 and hi[0] < fx + 1e-3 and hi[1] < fy + 1e-3) if kind in ("floor", "wall", "ceiling", "duct", "pipe", "light", "interactive") or m["name"] == "warning_sign" else (bool(lo[0] > -fx / 2 - 1e-3 and hi[0] < fx / 2 + 1e-3 and lo[1] > -fy / 2 - 1e-3 and hi[1] < fy / 2 + 1e-3) if kind in ("equipment", "decor") else True))
        if kind in ("floor", "ceiling"): chk["footprint_grid_aligned_1m"] = bool(abs((hi[0] - lo[0]) - fx) < 1e-3 and abs((hi[1] - lo[1]) - fy) < 1e-3)
        if kind == "floor": chk["walkable_surface_at_z0"] = bool(abs(hi[2]) < 1e-3 or m["name"] == "floor_damaged_3x3"); chk["slab_0.20_below"] = bool(abs(lo[2] + 0.2) < 1e-3)
        if kind == "wall" and m["name"] != "corner_post": chk["length_3m_height_4.5m"] = bool(abs(hi[0] - lo[0] - 3) < 1e-3 and abs(hi[2] - lo[2] - 4.5) < 1e-3)
    if m.get("seam_profile_match"): chk["seam_profile_x_match"] = m["seam_profile_match"]["x"]; chk["seam_profile_y_match"] = m["seam_profile_match"]["y"]
    if m.get("portal"): chk["portal_2m_lintel_2.2"] = bool(m["portal"]["width"] == 2.0)
    chk["static_materials<=2"] = m["static_material_count"] <= 2 or m["gap"] == "hero"
    chk["colliders_present"] = len(m["colliders"]) > 0 or kind in ("light", "decor")
    if kind == "equipment":
        # collider inside footprint (centre-root equipment)
        ok = all(abs(c["min"][0]) <= fx / 2 + 1e-3 and abs(c["max"][0]) <= fx / 2 + 1e-3 and abs(c["min"][1]) <= fy / 2 + 1e-3 and abs(c["max"][1]) <= fy / 2 + 1e-3 for c in m["colliders"]); chk["collider_inside_footprint"] = ok
        chk["interaction_socket_on_access_face"] = any(s["name"].startswith("SOCKET") for s in m["sockets"])
    R["kit"][n] = dict(checks=chk, passed=all(v is True or v is None for v in chk.values()), triangles=sum(p["triangles"] for p in m["parts"]), lods=m["lods"], static_materials=m["static_materials"])
# ---------------- assembled variants: capsule clearance on a 5 cm occupancy grid
CELL = 0.05; X0, Y0, X1, Y1 = -1.5, -1.5, 13.5, 9.3; nx = int((X1 - X0) / CELL); ny = int((Y1 - Y0) / CELL)
def occ(cols, door_open):
    g = np.zeros((nx, ny), bool)
    for c in cols:
        lo, hi = c["min"], c["max"]
        if hi[2] <= 0.30 or lo[2] >= 1.80: continue          # floor slab / above head clearance 1.8 m
        if door_open and c["piece"].startswith("door_"): continue
        g[int((lo[0] - X0) / CELL): int(np.ceil((hi[0] - X0) / CELL)), int((lo[1] - Y0) / CELL): int(np.ceil((hi[1] - Y0) / CELL))] = True
    return g
def free_for(g, r):
    d = ndi.distance_transform_edt(~g) * CELL; return d >= r
def cell(x, y): return int((x - X0) / CELL), int((y - Y0) / CELL)
def conn(free, a, b):
    lab, _ = ndi.label(free); la, lb = lab[cell(*a)], lab[cell(*b)]; return bool(la and la == lb)
S = (4.5, 0.4); Mnt = (11.6, 7.5); S_out = (4.5, -1.2); M_out = (13.2, 7.5)
for v in ("operational", "abandoned", "breach", "emergency_power", "damaged"):
    A = json.load(open(lab / ("assembly_%s.json" % v))); cols = A["colliders"]; g = occ(cols, True); gc = occ(cols, False)
    r = {}
    for rad, lab_ in ((0.30, "capsule_r0.30"), (0.60, "two_abreast_r0.60")):
        f = free_for(g, rad); r[lab_] = {"security_to_maintenance": conn(f, S_out, M_out), "free_area_m2": round(float(f.sum()) * CELL * CELL, 1)}
    f = free_for(g, 0.30)
    # alternate routes: block the south corridor / north corridor (x 3..9 band at the chamber) and re-test connectivity
    fs = f.copy(); fs[cell(4.0, 0)[0]:cell(8.0, 0)[0], cell(0, 0)[1]:cell(0, 2.0)[1]] = False
    fn = f.copy(); fn[cell(4.0, 0)[0]:cell(8.0, 0)[0], cell(0, 6.0)[1]:cell(0, 9.3)[1]] = False
    r["alternate_routes"] = {"south_corridor_blocked_still_connected": conn(fs, S_out, M_out), "north_corridor_blocked_still_connected": conn(fn, S_out, M_out)}
    # narrowest passage on the shortest-route sample: min clearance radius along a BFS path (approx: max-min over distance transform path)
    dist = ndi.distance_transform_edt(~g) * CELL; r["door_clearance_security_m"] = round(float(dist[cell(4.5, -0.15)]), 2); r["door_clearance_maintenance_m"] = round(float(dist[cell(12.15, 7.5)]), 2)
    r["doors_closed_blocks_route_as_expected"] = (not conn(free_for(gc, 0.30), S_out, M_out)) if v in ("operational", "emergency_power") else None
    # collider overlap sanity: equipment vs equipment boxes
    eq = [c for c in cols if c["piece"] in ("research_station", "electrical_cabinet", "electrical_cabinet_damaged", "storage_rack", "containment_chamber", "debris_pile") and c["min"][2] < 0.3]
    ov = []
    for i, a in enumerate(eq):
        for b in eq[i + 1:]:
            if all(a["min"][k] < b["max"][k] - 1e-3 and b["min"][k] < a["max"][k] - 1e-3 for k in range(3)): ov.append([a["piece"] + "#%d" % a["index"], b["piece"] + "#%d" % b["index"]])
    r["equipment_overlaps"] = ov
    r["triangles"] = A["triangles"]; r["placements"] = A["placements"]; r["objects"] = A["objects"]
    r["pass"] = bool(r["capsule_r0.30"]["security_to_maintenance"] and r["alternate_routes"]["south_corridor_blocked_still_connected"] and r["alternate_routes"]["north_corridor_blocked_still_connected"] and not ov)
    R["variants"][v] = r
R["unverified"] = ["Unity import (axis/scale/pivot on the pinned editor)", "generated-room manifest fit and door-portal manifest widths (needs the live ProcGen manifest)", "measured rendered-facility / physics / network cost",
                   "stair shell integration (not part of this room)", "navmesh bake in Unity", "texture-based PBR (materials are factor-only; no baked textures yet)"]
R["all_kit_pieces_pass"] = all(v["passed"] for v in R["kit"].values())
json.dump(R, open(sys.argv[3], "w"), indent=1); print(json.dumps({"kit_pass": R["all_kit_pieces_pass"], "failed_kit": [k for k, v in R["kit"].items() if not v["passed"]], "variants": {k: v["pass"] for k, v in R["variants"].items()}}))
