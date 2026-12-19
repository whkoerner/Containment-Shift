"""Trusted Blender refinement of a ComfyUI-generated mesh (organic or hard-surface). NEVER executes model-written code.
blender --background --factory-startup --python refine.py -- request.json outdir
request: {source_glb, out_name, isolate (none|main_subject), surface_smooth (0..3), expected_dims:[x,y,z]|null (x width, y depth, z height, metres), max_tris (LOD0), lod_ratios:[0.5,0.2],
          texture_size (default 2048), bake (default true), allow_rotate (default true)}
Writes <out_name>.blend/.fbx/.glb, <out_name>_LOD1/_LOD2.fbx, textures, previews (three_quarter/front/side/rear/top), refine_report.json."""
import bpy, bmesh, sys, os, json, pathlib, math, time
from mathutils import Vector

T0 = time.time()
def stamp(rep, k): rep.setdefault("timings_s", {})[k] = round(time.time() - T0, 1)


def mesh_objs(): return [o for o in bpy.data.objects if o.type == "MESH"]


def world_bounds(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def tri_count(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def integrity(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    nm_edges = sum(1 for e in bm.edges if not e.is_manifold)
    loose_v = sum(1 for v in bm.verts if not v.link_edges)
    # connected components
    seen = set(); comps = 0
    for v in bm.verts:
        if v.index in seen: continue
        comps += 1; stack = [v]
        while stack:
            x = stack.pop()
            if x.index in seen: continue
            seen.add(x.index)
            stack.extend(e.other_vert(x) for e in x.link_edges)
    res = {"vertices": len(bm.verts), "edges": len(bm.edges), "faces": len(bm.faces), "non_manifold_edges": nm_edges, "loose_vertices": loose_v, "components": comps}
    bm.free(); return res


def join_all():
    ms = mesh_objs()
    for o in bpy.data.objects: o.select_set(False)
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    if len(ms) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.rotation_mode = "XYZ"  # glTF import uses quaternions; without this every later yaw change was silently ignored (found 2026-12-18)
    return o


def clean(o, rep):
    me = o.data; n0 = len(me.vertices)
    bm = bmesh.new(); bm.from_mesh(me)
    size = max(Vector(world_bounds(o)[1]) - Vector(world_bounds(o)[0]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * 1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=size * 1e-7, edges=bm.edges)
    loose = [v for v in bm.verts if not v.link_edges]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    # drop tiny floating islands (< 0.2% of faces) left by the generator
    seen = {}; comps = []
    for f in bm.faces:
        if f.index in seen: continue
        stack = [f]; comp = []
        while stack:
            x = stack.pop()
            if x.index in seen: continue
            seen[x.index] = len(comps); comp.append(x)
            for e in x.edges:
                stack.extend(nf for nf in e.link_faces if nf.index not in seen)
        comps.append(comp)
    total = len(bm.faces); drop = [f for c in comps if len(c) < max(8, total * 0.002) for f in c]
    if len(comps) > 1 and drop and len(drop) < total * 0.05: bmesh.ops.delete(bm, geom=drop, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free(); me.update()
    rep["cleanup"] = {"vertices_before": n0, "vertices_after": len(me.vertices), "islands_removed": len(drop) and sum(1 for c in comps if len(c) < max(8, total * 0.002))}


def classify_components(o, rep, isolate="none"):
    """Separate pieces are NOT automatically defects: teeth, claws and spines are often separate shells inside or touching the body.
    attached  = bbox overlaps the main body's bbox grown by 10%  -> kept (anatomy/accessory)
    separate_subject = outside that box and >= 5% of the main body's faces -> e.g. a second creature copied from a multi-view sheet
    debris    = outside and small -> floating noise
    isolate='main_subject' deletes separate subjects and debris (never attached parts). The raw GLB is never modified."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    seen = {}; comps = []
    for f in bm.faces:
        if f.index in seen: continue
        stack = [f]; comp = []
        while stack:
            x = stack.pop()
            if x.index in seen: continue
            seen[x.index] = 1; comp.append(x)
            for e in x.edges: stack.extend(nf for nf in e.link_faces if nf.index not in seen)
        comps.append(comp)
    def bb(c):
        vs = {v for f in c for v in f.verts}
        return [min(v.co[i] for v in vs) for i in range(3)], [max(v.co[i] for v in vs) for i in range(3)]
    comps.sort(key=len, reverse=True)
    main = comps[0]; mn, mx = bb(main); g = [(mx[i] - mn[i]) * 0.10 for i in range(3)]
    out = []; drop = []
    for k, c in enumerate(comps):
        cmn, cmx = bb(c)
        if k == 0: kind = "main"
        else:
            overlap = all(cmx[i] >= mn[i] - g[i] and cmn[i] <= mx[i] + g[i] for i in range(3))
            kind = "attached" if overlap else ("separate_subject" if len(c) >= 0.05 * len(main) else "debris")
        out.append({"faces": len(c), "kind": kind, "size": [round(cmx[i] - cmn[i], 4) for i in range(3)]})
        if isolate == "main_subject" and kind in ("separate_subject", "debris"): drop.extend(c)
    if drop: bmesh.ops.delete(bm, geom=drop, context="FACES"); bm.to_mesh(o.data); o.data.update()
    bm.free()
    kinds = {k: sum(1 for x in out if x["kind"] == k) for k in ("main", "attached", "separate_subject", "debris")}
    rep["components"] = {"count": len(out), "by_kind": kinds, "isolate": isolate, "removed_faces": len(drop),
                         "main_share": round(len(main) / max(1, sum(x["faces"] for x in out)), 3), "list": out[:40]}
    return kinds


def surface_smooth(o, level, rep):
    """Light corrective smoothing of generator noise (level 0..3). Keeps silhouette; applied before baking/decimation."""
    if not level: return
    m = o.modifiers.new("cs_smooth", "CORRECTIVE_SMOOTH"); m.factor = 0.5; m.iterations = int(level) * 4; m.use_only_smooth = True if hasattr(m, "use_only_smooth") else False
    m.smooth_type = "LENGTH_WEIGHTED"
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier=m.name)
    rep["surface_smooth_level"] = int(level)


def align_yaw(o, rep):
    """Image-to-3D models come out turned the way the reference view was drawn (a three-quarter view gives a body rotated ~30-45 degrees),
    which inflates the bounding box and makes size checks meaningless. Rotate about Z so the footprint's minimum-area rectangle is axis-aligned.
    Only the yaw changes; proportions are never altered. Which end is the front stays unverified (recorded)."""
    import numpy as np
    vs = o.data.vertices; n = len(vs)
    co = np.empty(n * 3, dtype=np.float32); vs.foreach_get("co", co); xy = co.reshape(-1, 3)[:, :2]
    if n > 30000: xy = xy[np.random.default_rng(0).choice(n, 30000, replace=False)]
    best = (None, 0.0)
    for deg in np.arange(0.0, 90.0, 0.5):
        a = math.radians(deg); c, s_ = math.cos(a), math.sin(a)
        x = xy[:, 0] * c - xy[:, 1] * s_; y = xy[:, 0] * s_ + xy[:, 1] * c
        area = float((x.max() - x.min()) * (y.max() - y.min()))
        if best[0] is None or area < best[0]: best = (area, float(deg))
    if best[1]:
        o.rotation_euler[2] = math.radians(best[1]); bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    rep["yaw_alignment_deg"] = best[1]


def best_rotation_and_scale(o, expected, allow_rotate, rep):
    mn, mx = world_bounds(o); d = [mx[i] - mn[i] for i in range(3)]
    best = None
    rots = [0, 90, 180, 270] if allow_rotate else [0]
    for r in rots:
        dx, dy = (d[0], d[1]) if r in (0, 180) else (d[1], d[0])
        meas = [dx, dy, d[2]]
        r_ = [expected[i] / max(meas[i], 1e-9) for i in range(3)]
        f = 2.0 / (1.0 / min(r_) + 1.0 / max(r_))  # uniform scale that minimises the worst relative axis error (never non-uniform)
        err = max(abs(meas[i] * f - expected[i]) / expected[i] for i in range(3))
        if best is None or err < best[0]: best = (err, r, f, meas)
    err, r, f, meas = best
    rep["fit"] = {"measured_before": [round(x, 4) for x in d], "expected": expected, "rotation_z_deg": r, "uniform_scale": round(f, 5), "max_axis_error_after": round(err, 4)}
    if r:
        o.rotation_euler[2] = math.radians(r); bpy.context.view_layer.update(); bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    o.scale = (f, f, f); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return f


def ground_and_pivot(o):
    mn, mx = world_bounds(o)
    o.location = Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]))
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)


def color_attr_name(o):
    ca = o.data.color_attributes
    return ca[0].name if len(ca) else None


_VENDOR = pathlib.Path(__file__).resolve().parent.parent / "vendor" / ("py%d%d" % sys.version_info[:2])
if _VENDOR.exists() and str(_VENDOR) not in sys.path: sys.path.insert(0, str(_VENDOR))
try:
    if os.environ.get("CS_DISABLE_VENDOR") == "1": raise ImportError("vendor disabled by CS_DISABLE_VENDOR=1 (fallback test)")
    import fast_simplification as _fs   # MIT (pyvista/fast-simplification 0.2.0): quadric error metric decimation. Install: Install-Vendor.ps1 / vendor.lock.json
except Exception:
    _fs = None
DECIMATOR = "quadric(fast-simplification)" if _fs else "blender_collapse"


def decimate(o, target_tris, name):
    """Quadric-error decimation when available. Measured on CS-0010 (fluffy cat, 200k tris -> 18k): Blender COLLAPSE stalled at 22.8k and
    destroyed legs/face; quadric reached 18k exactly and kept ears, face, legs and paws. Collapse remains the recorded fallback."""
    n = tri_count(o)
    d = o.copy(); d.data = o.data.copy(); d.name = name; bpy.context.scene.collection.objects.link(d)
    if n <= target_tris: return d
    if _fs is not None:
        import numpy as np
        me = o.data; me.calc_loop_triangles()
        V = np.array([v.co[:] for v in me.vertices], np.float32); F = np.array([t.vertices[:] for t in me.loop_triangles], np.int64)
        V2, F2 = _fs.simplify(V, F, target_reduction=max(0.0, 1.0 - target_tris / max(len(F), 1)), agg=7)
        nm = bpy.data.meshes.new(name); nm.from_pydata(V2.tolist(), [], F2.tolist()); nm.update()
        for p in nm.polygons: p.use_smooth = True
        old = d.data; d.data = nm; bpy.data.meshes.remove(old)
        return d
    m = d.modifiers.new("tri", "TRIANGULATE"); m.quad_method = "BEAUTY"
    bpy.context.view_layer.objects.active = d; bpy.ops.object.modifier_apply(modifier=m.name)
    m = d.modifiers.new("dec", "DECIMATE"); m.decimate_type = "COLLAPSE"; m.ratio = max(0.001, target_tris / max(tri_count(d), 1)); m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=m.name)
    return d


def make_vertex_color_material(o, attr):
    mat = bpy.data.materials.new(o.name + "_vcol"); mat.use_nodes = True
    nt = mat.node_tree; bsdf = nt.nodes.get("Principled BSDF")
    a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_name = attr
    nt.links.new(a.outputs["Color"], bsdf.inputs["Base Color"]); bsdf.inputs["Roughness"].default_value = 0.6
    o.data.materials.clear(); o.data.materials.append(mat); return mat


def bake_texture(high, low, attr, size, outdir, tag, rep):
    """Bake the generator's vertex colours (high poly) onto an unwrapped low poly (select-to-active, EMIT pass, Cycles CPU)."""
    sc = bpy.context.scene
    # UV unwrap low poly
    bpy.ops.object.select_all(action="DESELECT"); low.select_set(True); bpy.context.view_layer.objects.active = low
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    # emission material on the high poly reading the colour attribute
    hm = bpy.data.materials.new("hp_emit"); hm.use_nodes = True; nt = hm.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = attr
    nt.links.new(at.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    high.data.materials.clear(); high.data.materials.append(hm)
    img = bpy.data.images.new(tag + "_basecolor", size, size, alpha=False); img.colorspace_settings.name = "sRGB"
    lm = bpy.data.materials.new(tag + "_mat"); lm.use_nodes = True; lnt = lm.node_tree; bsdf = lnt.nodes.get("Principled BSDF")
    tn = lnt.nodes.new("ShaderNodeTexImage"); tn.image = img; lnt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"]); bsdf.inputs["Roughness"].default_value = 0.6
    low.data.materials.clear(); low.data.materials.append(lm); lnt.nodes.active = tn
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1; sc.cycles.use_denoising = False
    sc.render.bake.use_selected_to_active = True; sc.render.bake.cage_extrusion = 0.01 * max(low.dimensions); sc.render.bake.max_ray_distance = 0.05 * max(low.dimensions)
    sc.render.bake.margin = 8
    bpy.ops.object.select_all(action="DESELECT"); high.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
    t = time.time(); bpy.ops.object.bake(type="EMIT"); rep["bake_seconds"] = round(time.time() - t, 1)
    p = os.path.join(outdir, tag + "_basecolor.png"); img.filepath_raw = p; img.file_format = "PNG"; img.save()
    img.pack()
    return p



def unwrap_low(low, angle_deg=89.0, margin=0.003, proxy_smooth=5):
    """UV unwrap with far fewer islands than the v1 66-degree unwrap on the noisy surface: unwrap a lightly smoothed proxy with identical
    topology, copy its UVs back, equalise island scale from the real 3D areas and pack. Measured on CS-0002 a03 LOD0 (50k tris):
    islands 1790 -> 865, sheet coverage 26% -> 52%, texel-density p5/p95 ratio 1.5 -> 6.2 (the cost; reported by qa_mesh)."""
    ctx = bpy.context
    px = low.copy(); px.data = low.data.copy(); ctx.scene.collection.objects.link(px)
    bpy.ops.object.select_all(action="DESELECT"); px.select_set(True); ctx.view_layer.objects.active = px
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    if proxy_smooth > 0: bpy.ops.mesh.vertices_smooth(factor=0.5, repeat=int(proxy_smooth))
    try: bpy.ops.uv.smart_project(angle_limit=math.radians(angle_deg), island_margin=margin, area_weight=0.0)
    except TypeError: bpy.ops.uv.smart_project(angle_limit=math.radians(angle_deg), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")
    if not low.data.uv_layers: low.data.uv_layers.new(name="UVMap")
    src = px.data.uv_layers.active.data
    for k, l in enumerate(low.data.uv_layers.active.data): l.uv = src[k].uv
    bpy.data.objects.remove(px, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT"); low.select_set(True); ctx.view_layer.objects.active = low
    ctx.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    try: bpy.ops.uv.average_islands_scale()
    except Exception: pass
    try: bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    except Exception: pass
    bpy.ops.object.mode_set(mode="OBJECT")


def repair_nonmanifold_edges(o, rep):
    """Edges shared by >2 faces: keep the two largest faces, delete the rest, then fill resulting small holes (<=8 sides). Recorded in the report."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.edges.ensure_lookup_table()
    bad = [e for e in bm.edges if len(e.link_faces) > 2]; kill = set()
    for e in bad:
        fs = sorted(e.link_faces, key=lambda f: -f.calc_area())
        for f in fs[2:]: kill.add(f)
    before = len(bm.faces)
    if kill: bmesh.ops.delete(bm, geom=list(kill), context="FACES_ONLY")
    filled = 0
    if kill:
        b = [e for e in bm.edges if len(e.link_faces) == 1]
        if b:
            r = bmesh.ops.holes_fill(bm, edges=b, sides=8); filled = len(r.get("faces", []))
    rep["nonmanifold_repair"] = {"edges_with_more_than_2_faces": len(bad), "faces_deleted": len(kill), "faces_filled": filled, "faces_before": before, "faces_after": len(bm.faces)}
    bm.to_mesh(o.data); bm.free(); o.data.update()


def shade_by_angle(o, sharp_deg):
    """Smooth shading everywhere except edges sharper than sharp_deg (stored as sharp edges, exported by glTF and FBX)."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); lim = math.radians(sharp_deg); n = 0
    for f in bm.faces: f.smooth = True
    for e in bm.edges:
        e.smooth = True
        if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) > lim: e.smooth = False; n += 1
    bm.to_mesh(o.data); bm.free(); o.data.update(); return n


AO_ATTR = "CS_AO"


def bake_high_ao(high, rep, samples=32):
    """Ambient occlusion of the SOURCE surface, baked once into a colour attribute on the high poly with every other mesh hidden from rendering.
    Fixes LOD-dependent darkening (measured 2026-12-19, CS-0010 AO mean 102/64/54/41 for LOD0..3; repro sphere 0.79/0.40/0.24): baking AO
    selected-to-active let the low poly itself and earlier LODs occlude the rays, and coarser LODs (further from the shell) went black.
    Each LOD then receives AO the same way it receives base colour: an EMIT transfer from the high poly (bounded ray distance)."""
    if AO_ATTR in high.data.color_attributes:
        rep.setdefault("ao_source", {"method": "high-poly vertex AO (others hidden), EMIT-transferred per LOD", "reused": True}); return AO_ATTR
    sc = bpy.context.scene; t = time.time(); saved = {}
    for o in sc.objects:
        if o.type == "MESH" and o != high: saved[o.name] = o.hide_render; o.hide_render = True
    ca = high.data.color_attributes.new(AO_ATTR, "FLOAT_COLOR", "POINT"); prev_active = high.data.color_attributes.active_color
    high.data.color_attributes.active_color = ca
    b = sc.render.bake; old = (b.use_selected_to_active, b.target, sc.cycles.samples)
    try:
        b.use_selected_to_active = False; b.target = "VERTEX_COLORS"; sc.cycles.samples = samples
        bpy.ops.object.select_all(action="DESELECT"); high.select_set(True); bpy.context.view_layer.objects.active = high
        bpy.ops.object.bake(type="AO")
    finally:
        b.use_selected_to_active, b.target, sc.cycles.samples = old
        for n, h in saved.items(): sc.objects[n].hide_render = h
        if prev_active is not None: high.data.color_attributes.active_color = prev_active
    rep["ao_source"] = {"method": "high-poly vertex AO (others hidden), EMIT-transferred per LOD", "samples": samples, "seconds": round(time.time() - t, 1)}
    return AO_ATTR


BAKE_MISS_TARGET = 0.005     # accept ray settings once <= 0.5% of island texels miss the source
BAKE_MISS_BLOCK = 0.02       # residual misses above 2% (after escalation) are an approval blocker: those texels are invented by filling


def _white_material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (1, 1, 1, 1)
    nt.links.new(e.outputs["Emission"], o.inputs["Surface"]); return m


def bake_hit_masks(high, low, size, cage, dist):
    """Two constant-white EMIT bakes at the LOD's own resolution, margin 0: `island` = texels inside low's UV islands, `hit` = texels whose
    selected-to-active ray found the source. island & ~hit are RAY MISSES (Blender leaves them black: black base colour, and an invalid
    (0,0,0) tangent normal that shades dark). Lets misses be told apart from genuinely dark colour."""
    import numpy as _np
    sc = bpy.context.scene; b = sc.render.bake; saved = (list(high.data.materials), list(low.data.materials), b.margin, b.use_selected_to_active, b.cage_extrusion, b.max_ray_distance)
    out = {}
    try:
        hw = _white_material("_hit_src"); high.data.materials.clear(); high.data.materials.append(hw)
        lw = _white_material("_hit_dst"); tn = lw.node_tree.nodes.new("ShaderNodeTexImage"); lw.node_tree.nodes.active = tn
        low.data.materials.clear(); low.data.materials.append(lw); b.margin = 0
        for key, s2a in (("island", False), ("hit", True)):
            img = bpy.data.images.new("_mask_" + key, size, size, alpha=False, float_buffer=False); img.colorspace_settings.name = "Non-Color"; tn.image = img
            bpy.ops.object.select_all(action="DESELECT"); low.select_set(True); bpy.context.view_layer.objects.active = low
            if s2a: high.select_set(True); b.cage_extrusion = cage; b.max_ray_distance = dist
            b.use_selected_to_active = s2a; bpy.ops.object.bake(type="EMIT")
            out[key] = _np.array(img.pixels[:], dtype=_np.float32).reshape(size, size, 4)[..., 0] > 0.5; bpy.data.images.remove(img)
        bpy.data.materials.remove(hw); bpy.data.materials.remove(lw)
    finally:
        high.data.materials.clear(); [high.data.materials.append(m) for m in saved[0]]
        low.data.materials.clear(); [low.data.materials.append(m) for m in saved[1]]
        b.margin, b.use_selected_to_active, b.cage_extrusion, b.max_ray_distance = saved[2:]
    return out["island"], out["hit"]


def choose_bake_rays(high, low, size, rep, name):
    """Smallest cage/ray distance whose miss share inside the islands is <= BAKE_MISS_TARGET (x1, x2, x4 of the defaults 1% / 5% of the LOD's
    largest dimension). Larger distances are only used when needed (they can pick up neighbouring parts). Returns (cage, dist, island, hit)."""
    m = max(low.dimensions); tried = []; best = None
    for k in (1, 2, 4):
        cage, dist = 0.01 * m * k, 0.05 * m * k
        isl, hit = bake_hit_masks(high, low, size, cage, dist); n = max(int(isl.sum()), 1); miss = float((isl & ~hit).sum()) / n
        tried.append({"scale": k, "cage": round(cage, 5), "ray_distance": round(dist, 5), "miss_share": round(miss, 5)})
        if best is None or miss < best[0]: best = (miss, cage, dist, isl, hit, k)
        if miss <= BAKE_MISS_TARGET: break
    rep.setdefault("bake_rays", {})[name] = {"tried": tried, "chosen_scale": best[5], "residual_miss_share": round(best[0], 5)}
    return best[1], best[2], best[3], best[4], best[0]


def fill_misses(img, missing, valid, size, normal=False):
    """Fill missed texels from valid neighbours (iterative 8-neighbour average; normals re-normalised). Deterministic; only touches `missing`."""
    import numpy as _np
    if not missing.any(): return 0
    P = _np.array(img.pixels[:], dtype=_np.float32).reshape(size, size, 4); todo = missing.copy(); ok = valid & ~missing; n0 = int(todo.sum())
    for _ in range(256):
        if not todo.any(): break
        acc = _np.zeros_like(P); cnt = _np.zeros((size, size), _np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0: continue
                okn = _np.roll(_np.roll(ok, dy, 0), dx, 1); acc += _np.roll(_np.roll(P, dy, 0), dx, 1) * okn[..., None]; cnt += okn
        grow = todo & (cnt > 0)
        if not grow.any(): break
        P[grow] = acc[grow] / cnt[grow][:, None]; ok |= grow; todo &= ~grow
    if normal:
        v = P[..., :3] * 2 - 1; v /= _np.maximum(_np.linalg.norm(v, axis=-1, keepdims=True), 1e-6); P[..., :3] = _np.where(missing[..., None], v * 0.5 + 0.5, P[..., :3])
    P[..., 3] = _np.where(missing, 1.0, P[..., 3]); img.pixels = P.ravel().tolist(); return n0


def bake_maps(high, low, attr, size, outdir, name, rep, margin_px):
    """Bake base colour (from the generator's vertex colours) and a tangent-space normal map (from the high-poly surface) onto `low`."""
    sc = bpy.context.scene
    hm = bpy.data.materials.new("hp_emit_" + name); hm.use_nodes = True; nt = hm.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    if attr:
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = attr; nt.links.new(at.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    high.data.materials.clear(); high.data.materials.append(hm)
    base = bpy.data.images.new(name + "_basecolor", size, size, alpha=False); base.colorspace_settings.name = "sRGB"
    nrm = bpy.data.images.new(name + "_normal", size, size, alpha=False, float_buffer=False); nrm.colorspace_settings.name = "Non-Color"
    lm = bpy.data.materials.new(name + "_mat"); lm.use_nodes = True; lnt = lm.node_tree; bsdf = lnt.nodes.get("Principled BSDF")
    tb = lnt.nodes.new("ShaderNodeTexImage"); tb.image = base; lnt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
    tn = lnt.nodes.new("ShaderNodeTexImage"); tn.image = nrm
    nm = lnt.nodes.new("ShaderNodeNormalMap"); nm.space = "TANGENT"; nm.uv_map = low.data.uv_layers.active.name
    lnt.links.new(tn.outputs["Color"], nm.inputs["Color"]); lnt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.6
    low.data.materials.clear(); low.data.materials.append(lm)
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1; sc.cycles.use_denoising = False
    b = sc.render.bake; t = time.time(); times = {}
    cage, dist, island, hit, miss = choose_bake_rays(high, low, size, rep, name); times["ray_check"] = round(time.time() - t, 1)
    missing = island & ~hit
    b.use_selected_to_active = True; b.cage_extrusion = cage; b.max_ray_distance = dist
    b.margin = int(margin_px); b.margin_type = "EXTEND"; b.normal_space = "TANGENT"
    bpy.ops.object.select_all(action="DESELECT"); high.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
    t = time.time(); lnt.nodes.active = tb; bpy.ops.object.bake(type="EMIT"); times["basecolor"] = round(time.time() - t, 1)
    t = time.time(); lnt.nodes.active = tn; bpy.ops.object.bake(type="NORMAL"); times["normal"] = round(time.time() - t, 1)
    filled = {"basecolor": fill_misses(base, missing, island, size), "normal": fill_misses(nrm, missing, island, size, normal=True)}
    if miss > BAKE_MISS_BLOCK:
        rep.setdefault("defects", []).append({"lod": name, "kind": "bake_ray_misses", "miss_share": round(miss, 4),
            "meaning": "rays from this LOD did not reach the source for %.1f%% of its texels even at 4x ray distance; those texels were filled from neighbours (invented)" % (miss * 100)})
    if os.environ.get("CS_BAKE_AO", "1") == "1":
        try:
            t = time.time(); ao = bpy.data.images.new(name + "_ao", size, size, alpha=False); ao.colorspace_settings.name = "Non-Color"
            ta = lnt.nodes.new("ShaderNodeTexImage"); ta.image = ao; lnt.nodes.active = ta
            ao_attr = bake_high_ao(high, rep)   # once per source; LODs never occlude it
            ao_node = nt.nodes.new("ShaderNodeAttribute"); ao_node.attribute_name = ao_attr; nt.links.new(ao_node.outputs["Color"], em.inputs["Color"])
            bpy.ops.object.select_all(action="DESELECT"); high.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
            bpy.ops.object.bake(type="EMIT"); times["ao"] = round(time.time() - t, 1); filled["ao"] = fill_misses(ao, missing, island, size)
            if attr: nt.links.new(at.outputs["Color"], em.inputs["Color"])   # restore the base-colour source of the high-poly emit material
            pa = os.path.join(outdir, name + "_ao.png"); ao.filepath_raw = pa; ao.file_format = "PNG"; ao.save()
            import numpy as _np
            A = _np.array(ao.pixels[:], dtype=_np.float32).reshape(size, size, 4)[..., 0]
            B = _np.array(base.pixels[:], dtype=_np.float32).reshape(size, size, 4)[..., :3]; lum = B @ _np.array([0.2126, 0.7152, 0.0722], dtype=_np.float32)
            rough = _np.clip(0.80 - 0.30 * lum + 0.10 * (1 - A), 0.35, 0.95)  # HEURISTIC (no measured roughness exists in the generator output)
            orm = _np.stack([A, rough, _np.zeros_like(A), _np.ones_like(A)], -1).astype(_np.float32)
            om = bpy.data.images.new(name + "_orm", size, size, alpha=False); om.colorspace_settings.name = "Non-Color"; om.pixels = orm.ravel().tolist()
            po = os.path.join(outdir, name + "_orm.png"); om.filepath_raw = po; om.file_format = "PNG"; om.save()
            msa = _np.stack([orm[..., 2], orm[..., 2], orm[..., 2], 1.0 - orm[..., 1]], -1).astype(_np.float32)   # Unity: R=metallic, A=smoothness
            mi = bpy.data.images.new(name + "_metallic_smoothness", size, size, alpha=True); mi.colorspace_settings.name = "Non-Color"; mi.alpha_mode = "STRAIGHT"; mi.pixels = msa.ravel().tolist()
            mi.filepath_raw = os.path.join(outdir, name + "_metallic_smoothness.png"); mi.file_format = "PNG"; mi.save()
            rep.setdefault("pbr_extra", {})[name] = {"ao": os.path.basename(pa), "orm": os.path.basename(po), "orm_channels": "R=AO(baked from source), G=roughness(HEURISTIC from albedo luminance and AO, not measured), B=metallic(0, organic, not measured)", "emission": "not generated: generator output has no emissive data"}
        except Exception as ex:
            rep.setdefault("pbr_extra_errors", []).append(repr(ex)[:200])
    pb = os.path.join(outdir, name + "_basecolor.png"); base.filepath_raw = pb; base.file_format = "PNG"; base.save(); base.pack()
    pn = os.path.join(outdir, name + "_normal.png"); nrm.filepath_raw = pn; nrm.file_format = "PNG"; nrm.save(); nrm.pack()
    rep.setdefault("bake_seconds_by_lod", {})[name] = times; rep["bake_rays"][name]["filled_texels"] = filled
    return pb, pn


def uv_coverage(o):
    """Fraction of the 0..1 UV square covered by faces (sum of UV polygon areas; overlaps counted twice)."""
    me = o.data
    if not me.uv_layers: return 0.0
    uv = me.uv_layers.active.data; tot = 0.0
    for p in me.polygons:
        pts = [uv[i].uv for i in p.loop_indices]
        tot += 0.5 * abs(sum(pts[k][0] * pts[(k + 1) % len(pts)][1] - pts[(k + 1) % len(pts)][0] * pts[k][1] for k in range(len(pts))))
    return tot


SHARP_EDGE_MAX_SHARE = 0.15   # above this the "hard edges" are surface noise, not design edges
UV_COVERAGE_MIN = 0.20        # below this most of the texture is wasted (blurry result)
DECIMATION_TOLERANCE = 1.10   # achieved may exceed target by at most 10%. Was 1.25; tightened 2026-12-19 after quadric measured within 0.1% on every CS-0010 LOD, while a 24.6% collapse overshoot (22425 vs 17999) slipped through at 1.25


def lod_guards(d, info, rep):
    """Fail-closed checks that make silent LOD/shading/UV failures visible (they were previously shipped unnoticed, e.g. CS-0010)."""
    defects = rep.setdefault("defects", [])
    if info["triangles"] > DECIMATION_TOLERANCE * info["target_triangles"]:
        defects.append({"lod": info["name"], "kind": "decimation_stalled", "achieved": info["triangles"], "target": info["target_triangles"],
                        "meaning": "Blender collapse decimation could not reduce this source (folded/noisy surface); this LOD is NOT lighter than requested."})
    ne = max(len(d.data.edges), 1); share = info["sharp_edges"] / ne; info["sharp_edge_share"] = round(share, 3)
    if share > SHARP_EDGE_MAX_SHARE:
        for e in d.data.edges: e.use_edge_sharp = False
        for f in d.data.polygons: f.use_smooth = True
        info["sharp_edges"] = 0
        defects.append({"lod": info["name"], "kind": "noisy_surface_shading", "sharp_edge_share": round(share, 3),
                        "action": "angle-based hard edges discarded, smooth shading used (prevents faceted triangle pattern); surface noise itself remains"})
    cov = uv_coverage(d); info["uv_coverage"] = round(cov, 3)
    if cov < UV_COVERAGE_MIN:
        defects.append({"lod": info["name"], "kind": "uv_coverage_low", "uv_coverage": round(cov, 3), "meaning": "most texture pixels are unused: low effective texel density"})


def build_lod_v2(hi, tris, name, size, outdir, attr, rep, sharp_deg, bake=True):
    """One LOD, decimated straight from the clean high-poly (not from an already UV-split lower LOD), unwrapped, shaded by angle, baked."""
    d = decimate(hi, tris, name); d.data.materials.clear()
    unwrap_low(d)
    nsharp = shade_by_angle(d, sharp_deg)
    info = {"name": name, "triangles": tri_count(d), "target_triangles": int(tris), "sharp_edges": nsharp, "texture_size": size}
    lod_guards(d, info, rep)
    if bake and attr:
        try:
            pb, pn = bake_maps(hi, d, attr, size, outdir, name, rep, margin_px=max(4, size // 128))
            info["basecolor"] = os.path.basename(pb); info["normal"] = os.path.basename(pn)
        except Exception as e:
            info["bake_error"] = repr(e)[:300]
            if attr: make_vertex_color_material(d, attr)
    return d, info


def organize_scene(hi, lod0, lods, rep):
    """Saved .blend opens clean: LOD0 visible; lower LODs and the high-poly source kept (eye icon / outliner) but hidden in viewport AND render,
    each in a named collection so they can be inspected one at a time. Fixes overlapping LOD surfaces (z-fighting) in the viewport; does NOT change topology."""
    sc = bpy.context.scene
    def coll(name, objs, hide):
        c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
        if c.name not in sc.collection.children: sc.collection.children.link(c)
        for ob in objs:
            for uc in list(ob.users_collection): uc.objects.unlink(ob)
            c.objects.link(ob); ob.hide_viewport = False; ob.hide_set(hide); ob.hide_render = hide
        return c
    coll("LOD0 (visible)", [lod0], False); coll("LODs lower (hidden)", lods, True); coll("Source high-poly (hidden, preserved)", [hi], True)
    vis = [ob.name for ob in sc.objects if ob.type == "MESH" and ob.visible_get()]
    rep["blend_state"] = {"visible_meshes": vis, "hidden_lods": [l.name for l in lods], "source": hi.name, "ok": vis == [lod0.name]}
    return vis


def render_previews(objs, outdir, tag):
    sc = bpy.context.scene
    for x in [x for x in bpy.data.objects if x.type in ("CAMERA", "LIGHT")]: bpy.data.objects.remove(x)
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    ctr = (mn + mx) / 2; size = max((mx - mn).length, 0.5)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 1000
    sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x = 800; sc.render.resolution_y = 600
    sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "TEXTURE"
    sc.display.shading.background_type = "VIEWPORT"; sc.display.shading.background_color = (0.32, 0.33, 0.35)  # mid grey: dark creatures stay readable
    sc.view_settings.exposure = 0.8; sc.display.shading.show_cavity = True
    views = {"three_quarter": (1.2, -1.4, 0.8), "front": (0, -2.0, 0.2), "side": (2.0, 0, 0.2), "rear": (0, 2.0, 0.2), "top": (0, -0.01, 2.2)}
    out = []
    for vn, d in views.items():
        cam.location = ctr + Vector(d) * size
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        fp = os.path.join(outdir, "%s_%s.png" % (tag, vn)); sc.render.filepath = fp
        bpy.ops.render.render(write_still=True); out.append(fp)
    return out


def main():
    a = sys.argv[sys.argv.index("--") + 1:]; req = json.load(open(a[0])); outdir = pathlib.Path(a[1]); outdir.mkdir(parents=True, exist_ok=True)
    tag = req.get("out_name", "asset"); rep = {"source": req["source_glb"], "tag": tag, "decimator": DECIMATOR}
    exp = req.get("expected_dims")
    if exp is not None and not (len(exp) == 3 and all(isinstance(v, (int, float)) and 0.02 <= v <= 30 for v in exp)): raise ValueError("expected_dims invalid")
    max_tris = int(req.get("max_tris", 30000)); size = int(req.get("texture_size", 2048))
    if not (256 <= size <= 4096) or not (500 <= max_tris <= 500000): raise ValueError("texture_size / max_tris out of range")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=req["source_glb"]); stamp(rep, "import")
    o = join_all(); o.name = tag + "_hi"
    rep["source_mesh"] = {"triangles": tri_count(o), "attributes": [a.name for a in o.data.color_attributes]}
    clean(o, rep); repair_nonmanifold_edges(o, rep); stamp(rep, "cleanup")
    iso = req.get("isolate", "none")
    if iso not in ("none", "main_subject"): raise ValueError("isolate must be none|main_subject")
    classify_components(o, rep, iso)
    lvl = int(req.get("surface_smooth", 0))
    if not 0 <= lvl <= 3: raise ValueError("surface_smooth 0..3")
    surface_smooth(o, lvl, rep); stamp(rep, "components")
    if req.get("align_yaw", True): align_yaw(o, rep)
    if exp: best_rotation_and_scale(o, exp, req.get("allow_rotate", True), rep)
    ground_and_pivot(o)
    attr = color_attr_name(o); rep["color_attribute"] = attr
    pipeline = req.get("pipeline", "v2"); rep["pipeline"] = pipeline
    if pipeline not in ("v1", "v2"): raise ValueError("pipeline must be v1|v2")
    if pipeline == "v2":
        sharp = float(req.get("sharp_angle", 60.0)); rep["sharp_angle_deg"] = sharp
        lods = []
        lod0, info0 = build_lod_v2(o, max_tris, tag + "_LOD0", size, str(outdir), attr, rep, sharp, bake=req.get("bake", True)); stamp(rep, "lod0")
        bpy.context.view_layer.update(); mn, mx = world_bounds(lod0); dims = [round(mx[i] - mn[i], 4) for i in range(3)]
        rep["lod0"] = {"triangles": tri_count(lod0), "dims_m": dims, "bbox_min": [round(x, 4) for x in mn], "integrity": integrity(lod0),
                       "texture": info0.get("basecolor"), "normal_map": info0.get("normal"), "texture_size": size, "sharp_edges": info0["sharp_edges"]}
        rep["high_poly_reference_triangles"] = tri_count(o)
        for i, r in enumerate(req.get("lod_ratios", [0.5, 0.2]), start=1):
            lsize = max(min(size, 512), size >> i)
            l, info = build_lod_v2(o, max(200, int(tri_count(lod0) * r)), "%s_LOD%d" % (tag, i), lsize, str(outdir), attr, rep, sharp, bake=req.get("bake", True))
            lods.append(l); rep.setdefault("lods", []).append(info)
        stamp(rep, "lods")
    else:
        lod0 = decimate(o, max_tris, tag + "_LOD0"); stamp(rep, "decimate_lod0")
        baked = None
        if attr and req.get("bake", True):
            try: baked = bake_texture(o, lod0, attr, size, str(outdir), tag, rep)
            except Exception as e: rep["bake_error"] = repr(e)[:400]
        if baked is None and attr:
            make_vertex_color_material(lod0, attr)
            # keep colour attribute on the decimated copy (modifier interpolates it)
        stamp(rep, "texture")
        lod0.data.update(); bpy.context.view_layer.update()
        mn, mx = world_bounds(lod0); dims = [round(mx[i] - mn[i], 4) for i in range(3)]
        rep["lod0"] = {"triangles": tri_count(lod0), "dims_m": dims, "bbox_min": [round(x, 4) for x in mn], "integrity": integrity(lod0), "texture": baked and os.path.basename(baked), "texture_size": baked and size}
        rep["high_poly_reference_triangles"] = tri_count(o)
        # LODs
        lods = []
        for i, r in enumerate(req.get("lod_ratios", [0.5, 0.2]), start=1):
            l = decimate(lod0, max(200, int(tri_count(lod0) * r)), "%s_LOD%d" % (tag, i)); l.data.materials.clear()
            for m in lod0.data.materials: l.data.materials.append(m)
            lods.append(l); rep.setdefault("lods", []).append({"name": l.name, "triangles": tri_count(l)})
        stamp(rep, "lods")

    # collider recommendation (never auto-applied)
    d = dims; hull_like = max(d[0], d[1]) / max(d[2], 1e-6)
    rep["collider_recommendation"] = {"primary": "capsule" if (hull_like < 1.6 and min(d[0], d[1]) / max(d[0], d[1]) > 0.55) else "box (or 2-3 box/capsule compounds for a long body)", "bounds_box_m": d,
                                      "note": "Recommendation only; the generator output has no authored colliders."}
    rep["rigging"] = {"status": "unrigged static mesh", "note": "Organic anatomy from an image model has no skeleton; rigging preparation = grounded pivot, uniform scale, applied transforms, clean topology. A rig must be authored separately.",
                      "pivot": "bottom centre at origin", "forward_axis": "unverified: rotated only to best match the expected footprint"}
    # remove high-poly from export set (kept in .blend, hidden)
    o.hide_render = True; o.hide_viewport = True
    # export
    for ob in bpy.data.objects: ob.select_set(False)
    lod0.select_set(True); bpy.context.view_layer.objects.active = lod0
    fbx = str(outdir / (tag + ".fbx")); glb = str(outdir / (tag + ".glb"))
    try: bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", bake_space_transform=True, path_mode="COPY", embed_textures=True); rep["fbx"] = os.path.basename(fbx)
    except Exception as e: rep["fbx_error"] = repr(e)[:300]
    try: bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_format="GLB"); rep["glb"] = os.path.basename(glb)
    except Exception as e: rep["glb_error"] = repr(e)[:300]
    for l in lods:
        bpy.ops.object.select_all(action="DESELECT"); l.select_set(True); bpy.context.view_layer.objects.active = l
        try: bpy.ops.export_scene.fbx(filepath=str(outdir / (l.name + ".fbx")), use_selection=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", bake_space_transform=True, path_mode="COPY", embed_textures=True)
        except Exception as e: rep.setdefault("lod_export_errors", []).append(repr(e)[:200])
        if rep.get("pipeline") == "v2":
            try: bpy.ops.export_scene.gltf(filepath=str(outdir / (l.name + ".glb")), use_selection=True, export_format="GLB")
            except Exception as e: rep.setdefault("lod_export_errors", []).append("glb " + repr(e)[:200])
    organize_scene(o, lod0, lods, rep)
    stamp(rep, "export")
    rep["previews"] = [os.path.basename(p) for p in render_previews([lod0], str(outdir), tag)]
    blend = str(outdir / (tag + ".blend"))
    bpy.ops.wm.save_as_mainfile(filepath=blend); rep["blend"] = os.path.basename(blend)
    stamp(rep, "done")
    rep["files"] = sorted(p.name for p in outdir.iterdir())
    json.dump(rep, open(outdir / "refine_report.json", "w"), indent=1)


if __name__ == "__main__":
  try:
      main()
  except Exception as e:
      import traceback
      p = pathlib.Path(sys.argv[sys.argv.index("--") + 2]) if "--" in sys.argv else pathlib.Path(".")
      p.mkdir(parents=True, exist_ok=True); json.dump({"error": repr(e), "trace": traceback.format_exc()[-3000:]}, open(p / "refine_report.json", "w"), indent=1); raise
