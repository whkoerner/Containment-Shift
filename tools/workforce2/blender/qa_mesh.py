"""Measured mesh QA for Containment Shift assets (runs inside Blender: blender -b -P qa_mesh.py -- request.json out_dir).

request: {"items": [{"label": str, "file": path, "texture": path|null}], "render": bool, "render_size": [w,h]}
Writes qa_mesh.json (measured values only; no subjective scoring) and optional standardized renders.

Everything here is a MEASUREMENT of the file: geometry integrity, normals/shading noise, UV quality, texture seams.
Whether a defect is visible or acceptable is a separate (human / judge) decision recorded elsewhere.
"""
import bpy, bmesh, sys, json, math, os, pathlib, time
from mathutils import Vector
import numpy as np

SCHEMA = 1


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"): bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx": bpy.ops.import_scene.fbx(filepath=path)
    else: raise ValueError("unsupported " + ext)
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    if not objs: raise ValueError("no mesh in " + path)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    for o in objs:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if len(objs) > 1: bpy.ops.object.join()
    return bpy.context.view_layer.objects.active, len(objs)


def stats(o):
    me = o.data
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    n_loaded = len(bm.verts)
    pts0 = np.array([v.co[:] for v in bm.verts]) if bm.verts else np.zeros((1, 3))
    diag0 = float(np.linalg.norm(pts0.max(0) - pts0.min(0)))
    # glTF/FBX split vertices at UV seams and hard edges: weld by position so topology numbers describe the surface, not the export
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5 * max(diag0, 1e-6))
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table(); bm.normal_update()
    pts = np.array([v.co[:] for v in bm.verts]) if bm.verts else np.zeros((1, 3))
    dims = pts.max(0) - pts.min(0); diag = float(np.linalg.norm(dims))
    r = {"vertices_as_loaded": n_loaded, "vertices_split_by_uv_or_normals": n_loaded - len(bm.verts), "vertices": len(bm.verts), "edges": len(bm.edges), "faces": len(bm.faces), "triangles": sum(len(f.verts) - 2 for f in bm.faces),
         "dims_m": [round(float(x), 4) for x in dims], "bbox_diag_m": round(diag, 4)}
    r["quads"] = sum(1 for f in bm.faces if len(f.verts) == 4); r["ngons"] = sum(1 for f in bm.faces if len(f.verts) > 4)
    r["loose_vertices"] = sum(1 for v in bm.verts if not v.link_edges)
    r["boundary_edges"] = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    r["non_manifold_edges"] = sum(1 for e in bm.edges if len(e.link_faces) not in (1, 2) or (len(e.link_faces) == 2 and not e.is_manifold))
    amin = (1e-9 * diag * diag)
    r["degenerate_faces"] = sum(1 for f in bm.faces if f.calc_area() < amin)
    # winding consistency: two faces sharing an edge must traverse it in opposite directions
    bad = 0; tot = 0
    for e in bm.edges:
        if len(e.link_faces) == 2:
            tot += 1
            l1, l2 = e.link_loops[0], e.link_loops[1]
            if l1.vert == l2.vert: bad += 1
    r["inconsistent_winding_edges"] = bad
    # islands
    seen = set(); isl = []
    for f in bm.faces:
        if f.index in seen: continue
        stack = [f]; seen.add(f.index); n = 0
        while stack:
            c = stack.pop(); n += 1
            for e in c.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); stack.append(g)
        isl.append(n)
    isl.sort(reverse=True)
    r["components"] = len(isl); r["component_faces_top"] = isl[:6]
    r["tiny_components"] = sum(1 for n in isl if n < 0.002 * max(len(bm.faces), 1) and n < 200)
    # normals outward test: signed volume sign (positive when outward for a closed mesh)
    vol = 0.0
    for f in bm.faces:
        vs = [v.co for v in f.verts]
        for i in range(1, len(vs) - 1): vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
    r["signed_volume"] = round(vol, 6)
    # smooth shading flag and shading noise: angle between vertex normal and face normal / dihedral angles
    r["faces_smooth_flag_pct"] = round(100.0 * sum(1 for f in bm.faces if f.smooth) / max(len(bm.faces), 1), 1)
    r["has_custom_split_normals"] = bool(me.has_custom_normals) if hasattr(me, "has_custom_normals") else None
    ang = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a = e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0); ang.append(a)
    ang = np.degrees(np.array(ang)) if ang else np.zeros(1)
    r["dihedral_deg"] = {"mean": round(float(ang.mean()), 2), "p90": round(float(np.percentile(ang, 90)), 2), "p99": round(float(np.percentile(ang, 99)), 2),
                        "pct_over_30": round(float((ang > 30).mean() * 100), 2), "pct_over_60": round(float((ang > 60).mean() * 100), 2), "pct_over_90": round(float((ang > 90).mean() * 100), 3)}
    # triangle quality: min-angle and aspect (skinny triangles shade badly after normal interpolation)
    skinny = 0; tri_n = 0; minang = []
    for f in bm.faces:
        if len(f.verts) != 3: continue
        tri_n += 1
        p = [v.co for v in f.verts]; a = [(p[(i + 1) % 3] - p[i]).length for i in range(3)]
        if min(a) < 1e-9: skinny += 1; continue
        # smallest angle via law of cosines
        ms = 180.0
        for i in range(3):
            b, c, aa = a[(i + 1) % 3], a[(i + 2) % 3], a[i]
            cos = max(-1.0, min(1.0, (b * b + c * c - aa * aa) / (2 * b * c))); ms = min(ms, math.degrees(math.acos(cos)))
        minang.append(ms)
        if ms < 10: skinny += 1
    if minang: r["tri_min_angle_deg"] = {"mean": round(float(np.mean(minang)), 1), "p5": round(float(np.percentile(minang, 5)), 1)}
    r["triangles_under_10deg_pct"] = round(100.0 * skinny / max(tri_n, 1), 2) if tri_n else None
    # self-intersection estimate on a sample (BVH overlap) - exact for small meshes, sampled otherwise
    try:
        from mathutils.bvhtree import BVHTree
        t = BVHTree.FromBMesh(bm); ov = t.overlap(t)
        # pairs of faces that share a vertex are not intersections
        n = 0
        for a, b in ov:
            if a == b: continue
            va = {v.index for v in bm.faces[a].verts}; vb = {v.index for v in bm.faces[b].verts}
            if va & vb: continue
            n += 1
        r["self_intersecting_face_pairs"] = n // 2
    except Exception as ex:
        r["self_intersecting_face_pairs"] = None; r["self_intersection_error"] = repr(ex)[:120]
    bm.free()
    # colour attributes / UV
    r["color_attributes"] = [a.name for a in me.color_attributes]
    r["uv_layers"] = [u.name for u in me.uv_layers]
    r["materials"] = [m.name if m else None for m in me.materials]
    return r


def uv_stats(o):
    me = o.data
    if not me.uv_layers: return None
    uv = me.uv_layers.active.data
    bm = bmesh.new(); bm.from_mesh(me); lay = bm.loops.layers.uv.active
    _pts = np.array([v.co[:] for v in bm.verts]); bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5 * float(np.linalg.norm(_pts.max(0) - _pts.min(0))))
    bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table(); lay = bm.loops.layers.uv.active
    n = len(bm.faces); par = list(range(n))
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    out_of = 0; ratios = []; uvarea = 0.0; area3 = 0.0; tris = []
    for f in bm.faces:
        pu = [l[lay].uv.copy() for l in f.loops]
        if any(not (-0.0001 <= p.x <= 1.0001 and -0.0001 <= p.y <= 1.0001) for p in pu): out_of += 1
        a2 = 0.0
        for i in range(1, len(pu) - 1):
            a2 += abs((pu[i] - pu[0]).cross(pu[i + 1] - pu[0])) / 2.0; tris.append((pu[0], pu[i], pu[i + 1]))
        a3 = f.calc_area(); uvarea += a2; area3 += a3
        if a3 > 1e-12 and a2 > 1e-12: ratios.append(math.log(a2 / a3))
    # island count by UV continuity across shared edges
    for e in bm.edges:
        if len(e.link_faces) == 2:
            f1, f2 = e.link_faces
            ok = True
            for v in e.verts:
                l1 = next(l for l in f1.loops if l.vert == v); l2 = next(l for l in f2.loops if l.vert == v)
                if (l1[lay].uv - l2[lay].uv).length > 1e-5: ok = False; break
            if ok:
                a, b = find(f1.index), find(f2.index)
                if a != b: par[a] = b
    islands = len({find(i) for i in range(n)})
    # overlap + coverage on a raster
    R = 1024; cnt = np.zeros((R, R), np.uint8)
    from PIL import Image, ImageDraw
    img = Image.new("L", (R, R), 0); d = ImageDraw.Draw(img)
    for a, b, c in tris: d.polygon([(a.x * R, (1 - a.y) * R), (b.x * R, (1 - b.y) * R), (c.x * R, (1 - c.y) * R)], fill=255)
    covered = int((np.asarray(img) > 0).sum())
    expected = uvarea * R * R
    overlap = max(0.0, 1.0 - covered / expected) if expected > 0 else 0.0
    rr = np.array(ratios) if ratios else np.zeros(1)
    bm.free()
    return {"faces_out_of_0_1": out_of, "islands": islands, "uv_area_total": round(uvarea, 4), "coverage_pct": round(100.0 * covered / (R * R), 1),
            "overlap_pct_estimate": round(100 * overlap, 2), "texel_density_log_std": round(float(rr.std()), 3),
            "texel_density_p5_p95_ratio": round(float(math.exp(np.percentile(rr, 95) - np.percentile(rr, 5))), 2)}


def texture_seams(o, tex_path):
    """Measured seam bleed: compare texture colours on both sides of each UV seam (same 3D edge, different UV)."""
    from PIL import Image
    if not tex_path or not os.path.exists(tex_path) or not o.data.uv_layers: return None
    im = np.asarray(Image.open(tex_path).convert("RGB")).astype(np.float32); H, W, _ = im.shape
    stat = {"size": [W, H], "mean_rgb": [round(float(x), 1) for x in im.reshape(-1, 3).mean(0)], "near_black_pct": round(float((im.max(2) < 8).mean() * 100), 2)}
    # coverage of non-black pixels (bake misses leave black)
    bm = bmesh.new(); bm.from_mesh(o.data); lay = bm.loops.layers.uv.active
    _pts = np.array([v.co[:] for v in bm.verts]); bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5 * float(np.linalg.norm(_pts.max(0) - _pts.min(0))))
    bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table(); lay = bm.loops.layers.uv.active
    diffs = []; seams = 0
    def samp(uv):
        x = min(W - 1, max(0, int(uv.x * W))); y = min(H - 1, max(0, int((1 - uv.y) * H))); return im[y, x]
    for e in bm.edges:
        if len(e.link_faces) != 2: continue
        f1, f2 = e.link_faces
        v0, v1 = e.verts
        a0 = next(l for l in f1.loops if l.vert == v0)[lay].uv; a1 = next(l for l in f1.loops if l.vert == v1)[lay].uv
        b0 = next(l for l in f2.loops if l.vert == v0)[lay].uv; b1 = next(l for l in f2.loops if l.vert == v1)[lay].uv
        if (a0 - b0).length > 1e-5 or (a1 - b1).length > 1e-5:
            seams += 1
            for t in (0.25, 0.5, 0.75):
                ca = samp(a0.lerp(a1, t)); cb = samp(b0.lerp(b1, t)); diffs.append(float(np.abs(ca - cb).mean()))
    bm.free()
    d = np.array(diffs) if diffs else np.zeros(1)
    stat.update({"seam_edges": seams, "seam_color_diff_mean": round(float(d.mean()), 2), "seam_color_diff_p90": round(float(np.percentile(d, 90)), 2), "seam_samples_over_30": round(float((d > 30).mean() * 100), 1)})
    return stat


def render_set(o, label, outdir, size):
    sc = bpy.context.scene
    for x in [x for x in bpy.data.objects if x.type in ("CAMERA", "LIGHT")]: bpy.data.objects.remove(x)
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    ctr = (mn + mx) / 2; sz = max((mx - mn).length, 0.5)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = 1000
    sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x, sc.render.resolution_y = size
    sh = sc.display.shading; sh.background_type = "VIEWPORT"; sh.background_color = (0.32, 0.33, 0.35); sc.view_settings.exposure = 0.6; sh.show_cavity = False
    out = {}
    views = {"3q": (1.1, -1.3, 0.7)}
    for mode in ("textured", "clay_smooth"):
        sh.light = "STUDIO"; sh.color_type = "TEXTURE" if mode == "textured" else "SINGLE"
        if mode != "textured": sh.single_color = (0.75, 0.75, 0.72)
        for vn, d in views.items():
            cam.location = ctr + Vector(d) * sz; cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
            fp = os.path.join(outdir, "%s_%s_%s.png" % (label, mode, vn)); sc.render.filepath = fp; bpy.ops.render.render(write_still=True); out["%s_%s" % (mode, vn)] = os.path.basename(fp)
    # close-up on the head/front region: front of the bbox at 35% distance
    cam.location = ctr + Vector((0.5, -0.55, 0.35)) * sz * 0.55
    cam.rotation_euler = (ctr + Vector((0, 0, 0.1 * sz)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sh.color_type = "TEXTURE"
    fp = os.path.join(outdir, "%s_closeup.png" % label); sc.render.filepath = fp; bpy.ops.render.render(write_still=True); out["closeup"] = os.path.basename(fp)
    # lit render (Cycles, honours normal maps, unlike Workbench): same camera as the close-up
    try:
        sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = int(os.environ.get("CS_QA_SAMPLES", "24")); sc.cycles.use_denoising = False
        sc.render.resolution_x, sc.render.resolution_y = int(size[0] * 0.67), int(size[1] * 0.67)
        w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.36, 0.38, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.8; sc.world = w
        for nm, loc, en in (("key", (2.5, -2.5, 3.0), 600), ("rim", (-3, 2, 2), 250)):
            ld = bpy.data.lights.new(nm, "AREA"); ld.energy = en; ld.size = 2.5; lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.location = ctr + Vector(loc)
            lo.rotation_euler = (ctr - lo.location).to_track_quat("-Z", "Y").to_euler()
        fp = os.path.join(outdir, "%s_lit_closeup.png" % label); sc.render.filepath = fp; bpy.ops.render.render(write_still=True); out["lit_closeup"] = os.path.basename(fp)
    except Exception as ex:
        out["lit_error"] = repr(ex)[:150]
    return out


def main():
    a = sys.argv[sys.argv.index("--") + 1:]; req = json.load(open(a[0])); outdir = pathlib.Path(a[1]); outdir.mkdir(parents=True, exist_ok=True)
    res = {"schema": SCHEMA, "blender": bpy.app.version_string, "items": []}
    for it in req["items"]:
        t = time.time(); rec = {"label": it["label"], "file": os.path.basename(it["file"])}
        try:
            o, nparts = load(it["file"]); rec["mesh_objects"] = nparts
            rec["geometry"] = stats(o); rec["uv"] = uv_stats(o); rec["texture"] = texture_seams(o, it.get("texture"))
            if req.get("render"): rec["renders"] = render_set(o, it["label"], str(outdir), req.get("render_size", [900, 700]))
        except Exception as e:
            import traceback; rec["error"] = repr(e); rec["trace"] = traceback.format_exc()[-800:]
        rec["seconds"] = round(time.time() - t, 1); res["items"].append(rec)
    json.dump(res, open(outdir / "qa_mesh.json", "w"), indent=1)


main()
