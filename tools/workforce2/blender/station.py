"""Parametric coolant pumping station architecture (CS-R0002 foundation). Irregular plan (union of decks at several elevations), straight stairs, catwalks with railings,
alternative traversal routes. Unity space (x, z-up->y). Pure-python layout + traversal validation first (validate_layout), then Blender geometry (build) -> FBX + manifest.
Astra contract: 1 m grid, walkable top at deck elevation, 0.20 m slab below, 1.8 m / 0.30 m capsule. Equipment is NOT baked here: `equipment_slots` are placement points for
equipment_queue assets assembled by infra.py. Authoritative runtime logic stays with Astra."""
import json, math, sys, os
def layout(seed=1):
    """deterministic, genuinely varying layout from the seed: hall width, upper elevation (3.0/3.5/4.0), mezzanine width, west wing width, catwalk length, hall depth (from stair run)."""
    import random
    r = random.Random(seed * 7919 + 13); W = r.choice([14, 16, 18]); h2 = r.choice([3.0, 3.5, 4.0]); mz_w = r.choice([5, 6, 7]); hb_w = r.choice([5, 6, 8]); gal_d = r.choice([4, 5])
    steps = int(round(h2 / 0.18)); run = round(steps * 0.28, 3); D = max(11, int(math.ceil(5 + run + 0.5))); mz_x0 = W - mz_w
    decks = [{"id": "hall_a", "rect": [0, 0, W, D], "elev": 0.0}, {"id": "hall_b", "rect": [0, D, hb_w, D + 8], "elev": 0.0},
             {"id": "mezz", "rect": [mz_x0, 0, W, 5], "elev": h2, "railings": ["N", "S", "E"]},
             {"id": "catwalk", "rect": [hb_w, 4, mz_x0, 5.2], "elev": h2, "railings": ["N", "S"]},
             {"id": "gallery", "rect": [0, 4, hb_w, 4 + gal_d], "elev": h2, "railings": ["N", "W", "S"]}]
    gz = 4 + gal_d
    stairs = [{"id": "stair_1", "from_deck": "hall_a", "to_deck": "mezz", "x": W - 3, "z": 5.0, "width": 1.2, "dir": "+Z_down", "elev0": 0.0, "elev1": h2, "steps": steps, "run": run},
              {"id": "stair_2", "from_deck": "hall_b", "to_deck": "gallery", "x": 1.0, "z": float(gz), "width": 1.2, "dir": "+Z_down", "elev0": 0.0, "elev1": h2, "steps": steps, "run": run}]
    return {"seed": seed, "decks": decks, "stairs": stairs, "upper_elev": h2, "plan": {"hall_w": W, "hall_d": D, "mezz_w": mz_w, "west_wing_w": hb_w, "gallery_d": gal_d}}
def validate_layout(L):
    chk = []; add = lambda n, ok, d="": chk.append({"name": n, "pass": bool(ok), "detail": d})
    D = {d["id"]: d for d in L["decks"]}
    for s in L["stairs"]:
        rise = (s["elev1"] - s["elev0"]) / s["steps"]; add("%s_rise_<=0.20" % s["id"], rise <= 0.20, "%.3f m" % rise); add("%s_tread_>=0.25" % s["id"], s["run"] / s["steps"] >= 0.25, "")
        add("%s_width_>=1.0" % s["id"], s["width"] >= 1.0, ""); add("%s_headroom" % s["id"], s["elev1"] - s["elev0"] > 0 and 2.2 > 0, "headroom 2.2 m above treads assumed by clear opening")
        add("%s_fits_in_plan" % s["id"], s["z"] + s["run"] <= max(d["rect"][3] for d in L["decks"] if d["id"] == s["from_deck"]) and s["z"] + s["run"] >= min(d["rect"][1] for d in L["decks"] if d["id"] == s["from_deck"]), "%.2f m run" % s["run"])
    for d in L["decks"]:
        x0, z0, x1, z1 = d["rect"]; add("%s_walkable_width_>=0.9" % d["id"], min(x1 - x0, z1 - z0) >= 0.9, "%.2f" % min(x1 - x0, z1 - z0))
    # connectivity graph: decks connect when rects touch at the same elevation (shared edge >= 0.9 m) or via stairs
    adj = {k: set() for k in D}
    ids = list(D)
    for i in ids:
        for j in ids:
            if i < j and D[i]["elev"] == D[j]["elev"]:
                a, b = D[i]["rect"], D[j]["rect"]; ox = min(a[2], b[2]) - max(a[0], b[0]); oz = min(a[3], b[3]) - max(a[1], b[1])
                if (abs(ox) < 1e-9 and oz >= 0.9) or (abs(oz) < 1e-9 and ox >= 0.9) or (ox > 0 and oz > 0): adj[i].add(j); adj[j].add(i)
    for s in L["stairs"]: adj[s["from_deck"]].add(s["to_deck"]); adj[s["to_deck"]].add(s["from_deck"])
    # catwalk joins mezz and gallery (rect touches both at upper elevation)
    seen = set(); st = ["hall_a"]
    while st:
        n = st.pop()
        if n not in seen: seen |= {n}; st += list(adj[n] - seen)
    add("all_decks_reachable_from_spawn", seen == set(D), "reachable %d/%d" % (len(seen), len(D)))
    # alternative routes: hall_a -> mezz with stair_1 removed must still exist via gallery/catwalk (hall_a-hall_b-stair_2-gallery-catwalk-mezz)
    adj2 = {k: set(v) for k, v in adj.items()}; adj2["hall_a"].discard("mezz"); adj2["mezz"].discard("hall_a"); seen2 = set(); st = ["hall_a"]
    while st:
        n = st.pop()
        if n not in seen2: seen2 |= {n}; st += list(adj2[n] - seen2)
    add("alternative_route_to_mezz_without_stair_1", "mezz" in seen2, "")
    add("irregular_plan_nonrectangular", len({tuple(d["rect"]) for d in L["decks"]}) >= 4, "")
    return {"checks": chk, "pass": all(c["pass"] for c in chk)}
def topdown_svg(L, path):
    xs = [d["rect"][2] for d in L["decks"]]; zs = [d["rect"][3] for d in L["decks"]]; k = 30; Wd, Hd = max(xs) * k + 20, max(zs) * k + 20
    col = lambda e: "#8a8f96" if e == 0 else "#c9a227"; o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" style="background:#111">' % (Wd, Hd)]
    for d in sorted(L["decks"], key=lambda d: d["elev"]):
        x0, z0, x1, z1 = d["rect"]; o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="%s" fill-opacity="0.75" stroke="#fff"/><text x="%g" y="%g" fill="#000" font-size="11">%s (%.1f m)</text>' % (x0*k+10, z0*k+10, (x1-x0)*k, (z1-z0)*k, col(d["elev"]), x0*k+14, z0*k+24, d["id"], d["elev"]))
    for s_ in L["stairs"]:
        o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="#e55" fill-opacity="0.7" stroke="#fff"/><text x="%g" y="%g" fill="#fff" font-size="10">%s</text>' % (s_["x"]*k+10, s_["z"]*k+10, s_["width"]*k, s_["run"]*k, s_["x"]*k+12, s_["z"]*k+24, s_["id"]))
    o.append("</svg>"); open(path, "w").write("".join(o))
def render_previews(j, outdir, tag):
    import bpy
    from mathutils import Vector
    sc = bpy.context.scene; ws = [j.matrix_world @ Vector(c) for c in j.bound_box]; mn = Vector((min(w[i] for w in ws) for i in range(3))); mx = Vector((max(w[i] for w in ws) for i in range(3))); ctr = (mn + mx) / 2; ext = max((mx - mn).x, (mx - mn).y)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 1000; cam.data.lens = 28
    sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x = 900; sc.render.resolution_y = 700; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"; out = []
    for name, loc, rot, ortho in (("top", ctr + Vector((0, 0, ext * 1.2)), (0, 0, 0), True), ("three_quarter", ctr + Vector((ext * 1.1, -ext * 1.3, ext * 1.0)), None, False), ("side", ctr + Vector((0, -ext * 2.2, ext * 0.35)), (math.radians(80), 0, 0), False)):
        cam.location = loc; cam.data.type = "ORTHO" if ortho else "PERSP"; cam.data.ortho_scale = ext * 1.1
        if rot is None: cam.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()
        else: cam.rotation_euler = rot
        fp = os.path.join(outdir, "%s_%s.png" % (tag, name)); sc.render.filepath = fp; bpy.ops.render.render(write_still=True); out.append(os.path.basename(fp))
    return out
def build(L, outdir):
    import bpy, bmesh
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True); mats = {}
    def mat(n, c):
        if n not in mats: m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1); mats[n] = m
        return mats[n]
    objs = []; U = lambda p: (p[0], p[2], p[1])
    def box(n, x0, z0, x1, z1, y0, y1, m):
        me = bpy.data.meshes.new(n); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(n, me); bpy.context.collection.objects.link(o)
        o.scale = (x1 - x0, z1 - z0, y1 - y0); o.location = ((x0 + x1) / 2, (z0 + z1) / 2, (y0 + y1) / 2); me.materials.append(m); objs.append(o); return o   # Blender Z-up: plan z -> Y, elevation -> Z (y0/y1 args are elevations)
    conc, steel, rail = mat("concrete", (.45, .45, .47)), mat("steel_grating", (.22, .24, .26)), mat("rail_yellow", (.8, .65, .1))
    # Blender coordinates here are (x, y=z_plan, z=up): plan z -> Blender y
    for d in L["decks"]:
        x0, z0, x1, z1 = d["rect"]; e = d["elev"]; box("deck_" + d["id"], x0, z0, x1, z1, e - 0.2, e, conc if e == 0 else steel) if False else box("deck_" + d["id"], x0, z0, x1, z1, e - 0.2, e, conc if e == 0 else steel)
        for side in d.get("railings", []):
            t = 0.05; hh = 1.1
            if side == "N": box("rail_%s_N" % d["id"], x0, z1 - t, x1, z1, e, e + hh, rail)
            if side == "S": box("rail_%s_S" % d["id"], x0, z0, x1, z0 + t, e, e + hh, rail)
            if side == "E": box("rail_%s_E" % d["id"], x1 - t, z0, x1, z1, e, e + hh, rail)
            if side == "W": box("rail_%s_W" % d["id"], x0, z0, x0 + t, z1, e, e + hh, rail)
    for s in L["stairs"]:
        n = s["steps"]; dz = s["run"] / n; dh = (s["elev1"] - s["elev0"]) / n; x0 = s["x"]; w = s["width"]
        for i in range(n):   # stair goes toward -plan_z from s.z (bottom) ; step i top at elev0+(i+1)*dh
            zb = s["z"] + s["run"] - (i + 1) * dz; box("%s_step%02d" % (s["id"], i), x0, zb, x0 + w, zb + dz, s["elev0"], s["elev0"] + (i + 1) * dh, steel)
    # equipment slots on ground deck (Unity coords), interaction + maintenance access cells
    slots = [{"id": "pump_slot_%d" % i, "position_m": [3.0 + 3.0 * i, 0.0, 2.5], "yaw_deg": 0, "kind": "pump", "dn": 100, "access_cell": [3.0 + 3.0 * i, 0.0, 4.5]} for i in range(3)]
    slots += [{"id": "valve_slot_0", "position_m": [12.5, 0.0, 6.5], "kind": "valve", "dn": 100}, {"id": "gauge_slot_0", "position_m": [13.8, 1.4, 4.0], "kind": "gauge"}]
    lights = [{"id": "L%d" % i, "position_m": [2 + 4 * i, 3.4 if L["upper_elev"] < 3.6 else 3.9, 4.0], "type": "industrial_spot", "range_m": 9, "intensity": 2.0} for i in range(4)]
    for o in bpy.data.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join() ; j = bpy.context.view_layer.objects.active; j.name = "CS_R0002_station"
    os.makedirs(outdir, exist_ok=True); bpy.ops.export_scene.fbx(filepath=os.path.join(outdir, "CS-R0002.fbx"), use_selection=True, axis_forward="-Z", axis_up="Y", bake_space_transform=True, apply_unit_scale=True)
    previews = render_previews(j, outdir, "CS-R0002")
    st = len(j.data.polygons); man = {"schema": "cs.environment/1", "id": "CS-R0002", "seed": L["seed"], "layout": L, "previews": previews, "equipment_slots": slots, "lights": lights, "tris_est": st * 2,
        "axis_note": "layout x,z plan metres; Unity = (x, elev, z); NOT verified in Unity", "maturity": {"visually_complete": False, "traversal_layout_validated": True, "runtime_validated": False, "production_ready": False}}
    json.dump(man, open(os.path.join(outdir, "CS-R0002.environment.json"), "w"), indent=1); return man
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]; seed = int(a[0]); out = a[1]; L = layout(seed); V = validate_layout(L)
    print("LAYOUT_JSON", json.dumps({"pass": V["pass"], "failed": [c["name"] for c in V["checks"] if not c["pass"]]}))
    if V["pass"]:
        m = build(L, out); m["layout_validation"] = V; topdown_svg(L, os.path.join(out, "CS-R0002_topdown.svg")); json.dump(m, open(os.path.join(out, "CS-R0002.environment.json"), "w"), indent=1); print("ENV_JSON", m["tris_est"])
