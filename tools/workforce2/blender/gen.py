"""Trusted parametric generators for the Workforce 2.0 production worker.

Run only by the worker, headless:
    blender --background --factory-startup --python gen.py -- <params.json> <outdir>

NO model-written code is ever executed here. The model only supplies numbers, which are validated and clamped
against SCHEMA before use. Families: machinery, modular_wall.
Units: metres, Z up, origin at base centre.
"""
import sys, json, math, random, os

SCHEMA = {
    "machinery": {
        "base_w": (0.3, 3.0), "base_l": (0.3, 4.0), "base_h": (0.03, 0.4),
        "housing_radius": (0.1, 1.0), "housing_length": (0.2, 2.0),
        "motor_radius": (0.08, 0.7), "motor_length": (0.15, 1.5),
        "pipe_radius": (0.03, 0.3), "pipe_length": (0.2, 2.0),
        "flange_scale": (1.3, 2.2), "flange_thickness": (0.01, 0.08),
        "ribs": (0, 12), "wear": (0.0, 1.0),
    },
    "modular_wall": {
        "width": (1.0, 8.0), "height": (1.5, 6.0), "thickness": (0.05, 0.6),
        "cols": (1, 8), "rows": (1, 6), "panel_inset": (0.0, 0.08), "rib_width": (0.02, 0.2),
        "trim_height": (0.0, 0.4), "door_width": (0.0, 3.0), "door_height": (0.0, 3.5), "wear": (0.0, 1.0),
    },
}
INT_KEYS = {"ribs", "cols", "rows"}
COLOR_KEYS = ("color_a", "color_b")  # RGB 0..1 lists


def validate_params(family, params):
    """Returns (clean_params, errors). Out-of-range or missing numbers are errors, not silently fixed."""
    errs, clean = [], {}
    sch = SCHEMA.get(family)
    if sch is None:
        return {}, ["unknown family %r" % family]
    for k, (lo, hi) in sch.items():
        v = params.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            errs.append("%s missing or not a number" % k); continue
        if v < lo or v > hi:
            errs.append("%s=%s outside allowed range [%s, %s]" % (k, v, lo, hi)); continue
        clean[k] = int(round(v)) if k in INT_KEYS else float(v)
    for ck in COLOR_KEYS:
        c = params.get(ck, [0.5, 0.5, 0.5])
        if not (isinstance(c, list) and len(c) == 3 and all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in c)):
            errs.append("%s must be [r,g,b] each 0..1" % ck); continue
        clean[ck] = [float(x) for x in c]
    clean["seed"] = int(params.get("seed", 0))
    if family == "modular_wall":
        if clean.get("door_width", 0) >= clean.get("width", 0) - 0.2: errs.append("door_width too large for width")
        if clean.get("door_height", 0) >= clean.get("height", 0) - 0.1: errs.append("door_height too large for height")
    return clean, errs


def predict_dims(family, p):
    """Pure-python mirror of the generator geometry: predicted bounding-box [x, y, z] after grounding/centering."""
    if family == "modular_wall":
        return [p["width"], p["thickness"], p["height"]]
    bw, bl, bh = p["base_w"], p["base_l"], p["base_h"]
    hr, hl, mr, ml, pr, pl = p["housing_radius"], p["housing_length"], p["motor_radius"], p["motor_length"], p["pipe_radius"], p["pipe_length"]
    fr, ft = pr * p["flange_scale"], p["flange_thickness"]
    axis_z = bh + max(hr, mr)
    hy = min(-bl / 2 + ml + hl / 2 + 0.02, bl / 2 - hl / 2 - 0.01); my = -bl / 2 + ml / 2 + 0.01
    top = axis_z + hr
    xs = [-bw / 2, bw / 2, -hr, hr, -mr, mr, -fr, fr, hr - 0.02, hr + pl - 0.02 + ft / 2]
    if p["ribs"] > 0: xs += [-mr * 1.06, mr * 1.06]
    ys = [-bl / 2, bl / 2, hy - hl / 2, hy + hl / 2, my - ml / 2, my + ml / 2, hy - fr, hy + fr]
    zs = [0, bh, axis_z - hr, axis_z + hr, axis_z - mr, axis_z + mr, top - 0.02 + pl + ft / 2, axis_z - fr, axis_z + fr]
    if p["ribs"] > 0: zs += [axis_z - mr * 1.06, axis_z + mr * 1.06]
    return [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]


def fit_params(family, params, expected, tol=0.03, iters=60):
    """Deterministic dimension fitting: adjust numeric params minimally so predict_dims matches `expected` (x,y,z).
    Keeps the model's design intent (small multiplicative steps, penalised deviation). Returns (params, predicted, changed_keys)."""
    sch = SCHEMA[family]; p = dict(params)
    tun = [k for k in (["width", "height", "thickness"] if family == "modular_wall" else
                       ["base_w", "base_l", "base_h", "housing_radius", "motor_radius", "housing_length", "motor_length", "pipe_length", "pipe_radius"])]
    def err(q):
        d = predict_dims(family, q)
        return sum(abs(d[i] - expected[i]) / max(expected[i], 1e-6) for i in range(3))
    def pen(q): return 0.02 * sum(abs(q[k] - params[k]) / max(params[k], 1e-6) for k in tun)
    best = err(p) + pen(p)
    for _ in range(iters):
        improved = False
        for k in tun:
            for f in (0.8, 0.9, 0.97, 1.03, 1.1, 1.25):
                q = dict(p); lo, hi = sch[k]; q[k] = min(hi, max(lo, p[k] * f))
                e = err(q) + pen(q)
                if e < best - 1e-9: p, best, improved = q, e, True
        if not improved: break
    changed = [k for k in tun if abs(p[k] - params[k]) > 1e-9]
    return p, predict_dims(family, p), changed


# ---------------------------------------------------------------- bpy side
def _bpy():
    import bpy, bmesh  # noqa
    from mathutils import Vector, Matrix  # noqa
    return bpy


def make_mat(name, rgb, rough=0.6, metal=0.0):
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
    m.diffuse_color = (rgb[0], rgb[1], rgb[2], 1)
    return m


def add_part(kind, name, mat, **kw):
    import bpy
    if kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=kw.get("verts", 32), radius=kw["r"], depth=kw["d"], location=kw["loc"], rotation=kw.get("rot", (0, 0, 0)))
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=kw["loc"])
        bpy.context.object.scale = kw["size"]
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    return o


def build_machinery(p, prefix):
    import bpy
    rnd = random.Random(p["seed"])
    wear = p["wear"]
    def tint(c, k=0.25):
        j = (rnd.random() - 0.5) * k * (0.3 + wear)
        return [min(1, max(0, x + j - wear * 0.12)) for x in c]
    steel = make_mat(prefix + "_Steel", tint(p["color_a"]), 0.55 + 0.3 * wear, 0.8)
    paint = make_mat(prefix + "_Paint", tint(p["color_b"]), 0.5 + 0.35 * wear, 0.1)
    dark = make_mat(prefix + "_Dark", [0.08, 0.08, 0.09], 0.7, 0.5)
    bw, bl, bh = p["base_w"], p["base_l"], p["base_h"]
    hr, hl, mr, ml, pr, pl = p["housing_radius"], p["housing_length"], p["motor_radius"], p["motor_length"], p["pipe_radius"], p["pipe_length"]
    parts = [add_part("box", prefix + "_Base", dark, loc=(0, 0, bh / 2), size=(bw, bl, bh))]
    yield parts[-1]
    axis_z = bh + max(hr, mr)
    # horizontal axis along Y: housing at +y side, motor at -y side, touching
    hy = -bl / 2 + ml + hl / 2 + 0.02
    my = -bl / 2 + ml / 2 + 0.01
    hy = min(hy, bl / 2 - hl / 2 - 0.01)
    parts.append(add_part("cyl", prefix + "_Housing", steel, r=hr, d=hl, loc=(0, hy, axis_z), rot=(math.pi / 2, 0, 0), verts=48))
    yield parts[-1]
    parts.append(add_part("cyl", prefix + "_Motor", paint, r=mr, d=ml, loc=(0, my, axis_z), rot=(math.pi / 2, 0, 0), verts=48))
    yield parts[-1]
    for i in range(p["ribs"]):
        t = (i + 0.5) / max(p["ribs"], 1)
        y = my - ml / 2 + ml * t
        parts.append(add_part("cyl", prefix + "_Rib%d" % i, paint, r=mr * 1.06, d=ml / (p["ribs"] * 3.0), loc=(0, y, axis_z), rot=(math.pi / 2, 0, 0), verts=32))
        yield parts[-1]
    # inlet: vertical pipe up from housing top, outlet: horizontal pipe out +X
    top = axis_z + hr
    parts.append(add_part("cyl", prefix + "_PipeUp", steel, r=pr, d=pl, loc=(0, hy, top + pl / 2 - 0.02), verts=24))
    yield parts[-1]
    parts.append(add_part("cyl", prefix + "_FlangeUp", steel, r=pr * p["flange_scale"], d=p["flange_thickness"], loc=(0, hy, top + pl - 0.02), verts=24))
    yield parts[-1]
    parts.append(add_part("cyl", prefix + "_PipeOut", steel, r=pr, d=pl, loc=(hr + pl / 2 - 0.02, hy, axis_z), rot=(0, math.pi / 2, 0), verts=24))
    yield parts[-1]
    parts.append(add_part("cyl", prefix + "_FlangeOut", steel, r=pr * p["flange_scale"], d=p["flange_thickness"], loc=(hr + pl - 0.02, hy, axis_z), rot=(0, math.pi / 2, 0), verts=24))
    yield parts[-1]


def build_modular_wall(p, prefix):
    import bpy
    rnd = random.Random(p["seed"])
    wear = p["wear"]
    def tint(c, k=0.2):
        j = (rnd.random() - 0.5) * k * (0.3 + wear)
        return [min(1, max(0, x + j - wear * 0.1)) for x in c]
    panel = make_mat(prefix + "_Panel", tint(p["color_a"]), 0.7 + 0.2 * wear, 0.3)
    frame = make_mat(prefix + "_Frame", tint(p["color_b"]), 0.5 + 0.3 * wear, 0.6)
    W, H, T = p["width"], p["height"], p["thickness"]
    cols, rows = p["cols"], p["rows"]
    rw = p["rib_width"]
    dw, dh = p["door_width"], p["door_height"]
    parts = []
    cw = (W - rw * (cols + 1)) / cols
    ch = (H - p["trim_height"] - rw * (rows + 1)) / rows
    for c in range(cols):
        for r in range(rows):
            x = -W / 2 + rw * (c + 1) + cw * c + cw / 2
            z = p["trim_height"] + rw * (r + 1) + ch * r + ch / 2
            if dw > 0 and abs(x) - cw / 2 < dw / 2 and (z - ch / 2) < dh:
                continue  # panel removed for door opening
            parts.append(add_part("box", "%s_P%d_%d" % (prefix, c, r), panel, loc=(x, p["panel_inset"], z), size=(cw, T - p["panel_inset"] * 2, ch)))
            yield parts[-1]
    # frame ribs
    for c in range(cols + 1):
        x = -W / 2 + rw / 2 + c * (cw + rw)
        if dw > 0 and abs(x) < dw / 2 - 1e-6:
            parts.append(add_part("box", "%s_VRibTop%d" % (prefix, c), frame, loc=(x, 0, (H + dh) / 2), size=(rw, T, H - dh)))
            yield parts[-1]
        else:
            parts.append(add_part("box", "%s_VRib%d" % (prefix, c), frame, loc=(x, 0, H / 2), size=(rw, T, H)))
            yield parts[-1]
    for r in range(rows + 1):
        z = p["trim_height"] + rw / 2 + r * (ch + rw)
        parts.append(add_part("box", "%s_HRib%d" % (prefix, r), frame, loc=(0, 0, z), size=(W, T, rw)))
        yield parts[-1]
    if p["trim_height"] > 0:
        parts.append(add_part("box", prefix + "_Trim", frame, loc=(0, 0, p["trim_height"] / 2), size=(W, T, p["trim_height"])))
        yield parts[-1]


FAMILIES = {"machinery": build_machinery, "modular_wall": build_modular_wall}


def join_and_ground(parts, name):
    import bpy
    from mathutils import Matrix, Vector
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name; o.data.name = name + "_Mesh"
    pts = [Vector(c) for c in o.bound_box]
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    off = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    o.data.transform(Matrix.Translation(-off))
    o.location = (0, 0, 0)
    bpy.ops.object.shade_smooth() if False else None
    return o


def metrics(o):
    from mathutils import Vector
    me = o.data; me.calc_loop_triangles()
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = [min(p[i] for p in pts) for i in range(3)]; mx = [max(p[i] for p in pts) for i in range(3)]
    return {"dims": [round(mx[i] - mn[i], 4) for i in range(3)], "bbox_min": [round(v, 4) for v in mn],
            "verts": len(me.vertices), "tris": len(me.loop_triangles), "materials": [m.name for m in me.materials if m]}


def render_previews(o, outdir, tag):
    """o: one object or a list of mesh objects. Views: three_quarter, front, side, rear, top."""
    import bpy
    from mathutils import Vector
    sc = bpy.context.scene
    objs = o if isinstance(o, (list, tuple)) else [o]
    for x in [x for x in bpy.data.objects if x.type in ("CAMERA", "LIGHT")]: bpy.data.objects.remove(x)
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ Vector(c) for ob in objs for c in ob.bound_box]
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    ctr = (mn + mx) / 2; size = max((mx - mn).length, 0.5)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.clip_end = 1000
    sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x = 800; sc.render.resolution_y = 600
    sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
    views = {"three_quarter": (1.2, -1.4, 0.8), "front": (0, -2.0, 0.2), "side": (2.0, 0, 0.2), "rear": (0, 2.0, 0.2), "top": (0, -0.01, 2.2)}
    out = []
    for vn, d in views.items():
        cam.location = ctr + Vector(d) * size
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        fp = os.path.join(outdir, "%s_%s.png" % (tag, vn)); sc.render.filepath = fp
        bpy.ops.render.render(write_still=True); out.append(fp)
    return out


def finish(o, clean, family, tag, outdir, report):
    import bpy
    report["metrics"] = metrics(o)
    blend = os.path.join(outdir, tag + ".blend"); fbx = os.path.join(outdir, tag + ".fbx"); glb = os.path.join(outdir, tag + ".glb")
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    try:
        bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", bake_space_transform=True)
        report["fbx"] = os.path.basename(fbx)
    except Exception as e:
        report["fbx_error"] = repr(e)[:300]
    try:
        bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_format="GLB"); report["glb"] = os.path.basename(glb)
    except Exception as e:
        report["glb_error"] = repr(e)[:300]
    report["previews"] = [os.path.basename(x) for x in render_previews(o, outdir, tag)]
    bpy.ops.wm.save_as_mainfile(filepath=blend); report["blend"] = os.path.basename(blend)
    report["ok"] = True
    json.dump(report, open(os.path.join(outdir, "gen_report.json"), "w"), indent=1)


def _view3d_all(bpy, shading="MATERIAL"):
    """Frame everything in every visible 3D viewport (live mode only)."""
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type != "VIEW_3D": continue
            sp = area.spaces.active
            try: sp.shading.type = shading
            except Exception: pass
            region = next((r for r in area.regions if r.type == "WINDOW"), None)
            if region:
                try:
                    with bpy.context.temp_override(window=win, area=area, region=region):
                        bpy.ops.view3d.view_all(center=False)
                except Exception:
                    pass
            area.tag_redraw()


def live(clean, family, tag, outdir, report, delay):
    """Mode A (Live Blender): same trusted operations, executed one component per timer tick in a VISIBLE Blender
    window so the owner can watch. Writes live_stages.json. Quits when done. No model-written code."""
    import bpy, time
    stages = []
    def stage(name):
        stages.append({"t": round(time.time(), 2), "stage": name}); json.dump(stages, open(os.path.join(outdir, "live_stages.json"), "w"), indent=1)
    gen = FAMILIES[family](clean, tag); parts = []; state = {"phase": "start"}
    def step():
        try:
            if state["phase"] == "start":
                for ob in list(bpy.data.objects): bpy.data.objects.remove(ob)
                stage("geometry creation started"); state["phase"] = "parts"; return delay
            if state["phase"] == "parts":
                try:
                    p = next(gen); parts.append(p); stage("component placed: " + p.name); _view3d_all(bpy); return delay
                except StopIteration:
                    state["phase"] = "join"; stage("materials applied (%d parts)" % len(parts)); return delay
            if state["phase"] == "join":
                o = join_and_ground(parts, tag); state["o"] = o; stage("joined, origin grounded at base centre"); _view3d_all(bpy); state["phase"] = "finish"; return delay * 2
            if state["phase"] == "finish":
                stage("exporting FBX/GLB, rendering previews, saving .blend"); finish(state["o"], clean, family, tag, outdir, report); stage("done")
                state["phase"] = "quit"; return max(delay * 2, 1.0)
            bpy.ops.wm.quit_blender(); return None
        except Exception as e:
            report["live_error"] = repr(e)[:500]; json.dump(report, open(os.path.join(outdir, "gen_report.json"), "w"), indent=1)
            bpy.ops.wm.quit_blender(); return None
    bpy.app.timers.register(step, first_interval=1.5)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    params_path, outdir = argv[0], argv[1]
    live_delay = float(argv[argv.index("--live") + 1]) if "--live" in argv else None
    spec = json.load(open(params_path))
    family = spec["family"]; tag = spec.get("tag", "asset")
    clean, errs = validate_params(family, spec["params"])
    report = {"family": family, "seed": clean.get("seed"), "params": clean, "param_errors": errs, "ok": False, "live": live_delay is not None}
    os.makedirs(outdir, exist_ok=True)
    if errs:
        json.dump(report, open(os.path.join(outdir, "gen_report.json"), "w"), indent=1); sys.exit(3)
    import bpy
    if live_delay is not None and not bpy.app.background:
        live(clean, family, tag, outdir, report, max(0.0, min(live_delay, 10.0))); return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = list(FAMILIES[family](clean, tag))
    o = join_and_ground(parts, tag)
    finish(o, clean, family, tag, outdir, report)


if __name__ == "__main__":
    main()
