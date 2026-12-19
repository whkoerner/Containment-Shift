"""CS-R0001 assembly: places kit pieces on the 1 m grid, builds the five variants (operational, abandoned, breach, emergency_power, damaged),
exports one GLB/FBX per variant, writes world colliders to JSON for the clearance check, and renders neutral / emergency / dark lighting previews.
    blender -b --factory-startup -P room_assemble.py -- out_dir [render=1]
Runs trusted code only. Needs room_kit.py next to it."""
import bpy, sys, os, json, math, pathlib, time
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import room_kit as K

W, D = 12.0, 9.0


def base_layout():
    L = []
    def add(p, x, y, r=0, **k): L.append(dict(piece=p, x=x, y=y, rot=r, **k))
    for ix in range(4):
        for iy in range(3):
            add("floor_drain_3x3" if (ix, iy) in ((1, 1), (2, 1)) else "floor_3x3", ix * 3, iy * 3, tag="floor_%d_%d" % (ix, iy)); add("ceiling_3x3", ix * 3, iy * 3, tag="ceil_%d_%d" % (ix, iy))
    for ix in range(4): add("wall_door_3m" if ix == 1 else "wall_3m", ix * 3, -0.3, 0, tag="south_%d" % ix)
    for ix in range(4): add("wall_window_3m" if ix in (1, 2) else "wall_3m", ix * 3 + 3, 9.3, 180, tag="north_%d" % ix)
    for iy in range(3): add("wall_window_3m" if iy == 1 else "wall_3m", -0.3, iy * 3 + 3, -90, tag="west_%d" % iy)
    for iy in range(3): add("wall_door_3m" if iy == 2 else "wall_3m", 12.3, iy * 3, 90, tag="east_%d" % iy)
    for x, y in ((-0.3, -0.3), (12.0, -0.3), (-0.3, 9.0), (12.0, 9.0)): add("corner_post", x, y, tag="corner")
    add("door_security", 4.5, -0.15, 0, tag="door_security"); add("door_maintenance", 12.15, 7.5, 90, tag="door_maintenance")
    add("containment_chamber", 6, 4, 0, tag="chamber")
    add("research_station", 1.0, 8.5, 0); add("research_station", 3.0, 8.5, 0); add("research_station", 0.5, 5.0, 90)
    for y in (3.5, 4.5, 5.5): add("electrical_cabinet", 11.7, y, -90, tag="cabinet")
    add("storage_rack", 1.0, 0.3, 180, tag="rack_sw"); add("storage_rack", 9.0, 0.3, 180, tag="rack_se"); add("storage_rack", 3.0, 5.5, 90, tag="rack_free"); add("storage_rack", 10.0, 8.7, 180, tag="rack_ne")
    for x in (0.0, 3.0, 6.0, 9.0): add("pipe_straight_3m", x, 8.6, 0, tag="pipe_%d" % x)
    for x in (0.0, 3.0, 6.0, 9.0): add("vent_duct_3m", x, 1.0, 0, tag="duct_%d" % x)
    add("valve_wheel", 6.0, 8.3, 0, tag="valve"); add("valve_wheel", 9.5, 8.3, 0, tag="valve")
    for x in (1.8, 5.8, 9.8): add("emergency_light", x, 0.0, 0, tag="elight")
    for x in (1.8, 5.8, 9.8): add("emergency_light", x + 0.4, 9.0, 180, tag="elight")
    add("warning_sign", 3.2, 0.0, 0, tag="sign"); add("warning_sign", 7.2, 0.0, 0, tag="sign"); add("warning_sign", 12.0, 6.0, 90, tag="sign")
    return L


def variant(name):
    L = base_layout(); st = dict(door_deg=0.0, door_m_deg=0.0, indicator=(0.1, 0.9, 0.2), ind_strength=3.0, lights="normal", cab_open=0.0)
    def swap(tag, new):
        for e in L:
            if e.get("tag") == tag: e["piece"] = new
    def swap_at(tag, idx, new):
        n = 0
        for e in L:
            if e.get("tag") == tag:
                if n == idx: e["piece"] = new
                n += 1
    def add(p, x, y, r=0, **k): L.append(dict(piece=p, x=x, y=y, rot=r, **k))
    if name == "abandoned":
        st.update(door_deg=55, door_m_deg=30, ind_strength=0.0, lights="dark", cab_open=70); add("debris_pile", 2.0, 3.0, 20); add("debris_pile", 9.8, 2.0, 70); swap("floor_0_2", "floor_damaged_3x3")
    elif name == "breach":
        st.update(door_deg=95, ind_strength=0.5, indicator=(0.9, 0.2, 0.1), lights="emergency"); swap("north_1", "wall_window_broken_3m")
        swap_at("pipe_3", 0, "pipe_broken"); swap("floor_1_2", "floor_damaged_3x3"); add("debris_pile", 5.0, 7.0, 10); add("debris_pile", 7.6, 7.6, 100); add("debris_pile", 6.0, 0.9, 0)
        for e in L:
            if e["piece"] == "containment_chamber": e["breached"] = True
    elif name == "emergency_power":
        st.update(indicator=(0.95, 0.12, 0.08), ind_strength=6.0, lights="emergency")
    elif name == "damaged":
        st.update(door_deg=20, lights="emergency", indicator=(0.9, 0.6, 0.1), ind_strength=1.5); swap_at("cabinet", 0, "electrical_cabinet_damaged"); swap_at("cabinet", 2, "electrical_cabinet_damaged")
        swap_at("pipe_6", 0, "pipe_broken"); swap("floor_2_0", "floor_damaged_3x3"); swap("west_1", "wall_window_broken_3m"); add("debris_pile", 1.5, 6.8, 40)
    return L, st


def place(P, e):
    r = math.radians(e["rot"]); M = Matrix.Translation(Vector((e["x"], e["y"], 0))) @ Matrix.Rotation(r, 4, "Z")
    roots = [p["obj"] for p in P["parts"] if p["obj"].parent is None]
    for o in roots: o.matrix_world = M @ o.matrix_world
    return M


def box_world(M, lo, hi):
    pts = [M @ Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return [min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)], [max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)]


def build_variant(name, out, render):
    bpy.ops.wm.read_factory_settings(use_empty=True); K.MATS.clear(); K.make_materials()
    L, st = variant(name); world_cols = []; all_objs = []; tris = 0; per_piece = {}
    ind = K.MATS["CS_Indicator"]; b = ind.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*st["indicator"], 1)
    b.inputs["Emission Color"].default_value = (*st["indicator"], 1); b.inputs["Emission Strength"].default_value = st["ind_strength"]
    for i, e in enumerate(L):
        P = K.build_piece(e["piece"])
        for p in P["parts"]: p["obj"].name = "%s__%03d_%s" % (e["piece"], i, p["obj"].name)
        if e.get("breached"):
            for p in list(P["parts"]):
                if p["role"] == "glass": bpy.data.objects.remove(p["obj"], do_unlink=True); P["parts"].remove(p)
        M = place(P, e)
        for p in P["parts"]:
            o = p["obj"]
            if p["role"] == "hinge":
                ang = st["door_deg"] if "security" in e["piece"] else st["door_m_deg"]; o.rotation_euler = (0, 0, math.radians(ang))
            if p["role"] == "door" and "cabinet" in o.name and st["cab_open"]: o.rotation_euler = (0, 0, math.radians(st["cab_open"]))
            all_objs.append(o)
            if o.type == "MESH": o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
        for lo, hi in P["colliders"]:
            wl, wh = box_world(M, lo, hi); world_cols.append(dict(piece=e["piece"], tag=e.get("tag"), min=[round(v, 4) for v in wl], max=[round(v, 4) for v in wh], index=i))
        per_piece[e["piece"]] = per_piece.get(e["piece"], 0) + 1
    bpy.context.view_layer.update()
    # export the whole demonstration room
    bpy.ops.object.select_all(action="DESELECT")
    for o in all_objs: o.select_set(True)
    bpy.context.view_layer.objects.active = all_objs[0]
    base = str(out / ("lab_%s" % name))
    bpy.ops.export_scene.gltf(filepath=base + ".glb", use_selection=True, export_format="GLB", export_yup=True)
    bpy.ops.export_scene.fbx(filepath=base + ".fbx", use_selection=True, add_leaf_bones=False, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", bake_space_transform=True, object_types={"MESH", "EMPTY"})
    info = dict(variant=name, state=st, placements=len(L), per_piece=per_piece, triangles=tris, objects=len(all_objs), colliders=world_cols, layout=L, files=[os.path.basename(base) + ".glb", os.path.basename(base) + ".fbx"])
    json.dump(info, open(out / ("assembly_%s.json" % name), "w"), indent=1)
    if render: render_modes(name, st, out, all_objs)
    return info


def render_modes(name, st, out, objs):
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = int(os.environ.get("CS_LIGHT_SAMPLES", "20")); sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = 640, 360
    try: sc.cycles.device = "CPU"
    except Exception: pass
    for o in objs:
        if o.name.startswith("ceiling_3x3"): o.hide_render = True
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 18
    views = {"overview": ((11.0, 0.9, 3.4), (5.2, 5.0, 1.2)), "entrance": ((4.5, -0.1, 1.65), (6.5, 5.0, 1.4))}
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    lights = []
    def L(kind, loc, energy, color, size=1.0):
        d = bpy.data.lights.new("l", kind); d.energy = energy; d.color = color
        if kind == "AREA": d.size = size
        o = bpy.data.objects.new("l", d); o.location = loc; sc.collection.objects.link(o); lights.append(o); return o
    modes = {}
    modes["normal"] = (0.02, [(x, y, 4.2) for x in (1.5, 4.5, 7.5, 10.5) for y in (1.5, 4.5, 7.5)], "AREA", 420, (1.0, 0.97, 0.9))
    modes["emergency"] = (0.004, [(x, 0.4, 3.6) for x in (2.0, 6.0, 10.0)] + [(x, 8.6, 3.6) for x in (2.0, 6.0, 10.0)], "POINT", 120, (1.0, 0.1, 0.05))
    modes["dark"] = (0.0008, [(6.0, 4.5, 2.0)], "POINT", 2, (0.5, 0.6, 0.9))
    for mode, (amb, pos, kind, en, col) in modes.items():
        for o in lights: bpy.data.objects.remove(o, do_unlink=True)
        lights.clear(); w.node_tree.nodes["Background"].inputs["Color"].default_value = (amb * 3, amb * 3, amb * 4, 1); w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
        for p in pos: L(kind, p, en, col, 2.5)
        for vn, (cp, tp) in views.items():
            cam.location = cp; cam.rotation_euler = (Vector(tp) - Vector(cp)).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = str(out / "renders" / ("lab_%s_%s_%s.png" % (name, mode, vn))); (out / "renders").mkdir(exist_ok=True); bpy.ops.render.render(write_still=True)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]; out = pathlib.Path(a[0]); out.mkdir(parents=True, exist_ok=True)
    render = len(a) > 1 and a[1].startswith("render=1"); names = a[2].split(",") if len(a) > 2 else ["operational", "abandoned", "breach", "emergency_power", "damaged"]
    res = {}
    for n in names: t = time.time(); res[n] = build_variant(n, out, render); res[n]["colliders"] = len(res[n]["colliders"]); res[n]["seconds"] = round(time.time() - t, 1); print(n, res[n]["triangles"], res[n]["seconds"])
    json.dump(res, open(out / "assembly_summary.json", "w"), indent=1)


main()
