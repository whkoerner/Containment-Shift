"""Technical validation of an exported asset, in a CLEAN Blender process (export -> reimport check).
    blender --background --factory-startup --python validate.py -- <validation_request.json> <out_report.json>
Request: {"file": "<fbx path>", "expected_dims": [x,y,z] (Blender Z-up, metres, optional), "dim_tolerance": 0.1,
          "max_tris": int, "min_tris": int, "require_materials": true}
"""
import sys, json, os


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    req = json.load(open(argv[0])); out = argv[1]
    import bpy, bmesh
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    checks = []
    rep = {"file": req["file"], "checks": checks}

    def chk(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    path = req["file"]
    chk("file_exists", os.path.exists(path), path)
    if not os.path.exists(path):
        rep["ok"] = False; json.dump(rep, open(out, "w"), indent=1); return
    try:
        if path.lower().endswith(".fbx"):
            bpy.ops.import_scene.fbx(filepath=path, axis_forward="-Z", axis_up="Y")
        else:
            bpy.ops.import_scene.gltf(filepath=path)
        chk("reimport", True)
    except Exception as e:
        chk("reimport", False, repr(e)[:300]); rep["ok"] = False; json.dump(rep, open(out, "w"), indent=1); return
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    chk("nonempty_geometry", len(meshes) > 0, "%d mesh objects" % len(meshes))
    if not meshes:
        rep["ok"] = False; json.dump(rep, open(out, "w"), indent=1); return
    tris = verts = 0; pts = []; mats = set(); nonmanifold = loose = 0
    for o in meshes:
        me = o.data; me.calc_loop_triangles(); tris += len(me.loop_triangles); verts += len(me.vertices)
        pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
        mats |= {m.name for m in me.materials if m}
        bm = bmesh.new(); bm.from_mesh(me)
        nonmanifold += sum(1 for e in bm.edges if not e.is_manifold)
        loose += sum(1 for v in bm.verts if not v.link_edges)
        bm.free()
    mn = [min(p[i] for p in pts) for i in range(3)]; mx = [max(p[i] for p in pts) for i in range(3)]
    dims = [mx[i] - mn[i] for i in range(3)]
    rep.update(dims=[round(d, 4) for d in dims], bbox_min=[round(v, 4) for v in mn], tris=tris, verts=verts, materials=sorted(mats),
               nonmanifold_edges=nonmanifold, loose_verts=loose, mesh_objects=len(meshes))
    chk("valid_dimensions", all(0.01 < d < 100 for d in dims), str(rep["dims"]))
    if req.get("expected_dims"):
        tol = req.get("dim_tolerance", 0.1); ex = req["expected_dims"]
        bad = [(i, dims[i], ex[i]) for i in range(3) if abs(dims[i] - ex[i]) > tol * max(ex[i], 1e-6)]
        chk("dimensions_match_spec", not bad, "dims=%s expected=%s tol=%s" % (rep["dims"], ex, tol))
    chk("pivot_at_base", abs(mn[2]) < 0.02, "bbox min z=%.4f" % mn[2])
    chk("pivot_centered_xy", abs((mn[0] + mx[0]) / 2) < 0.05 * max(dims[0], 1) and abs((mn[1] + mx[1]) / 2) < 0.05 * max(dims[1], 1), "centre=%.3f,%.3f" % ((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2))
    chk("triangle_budget", req.get("min_tris", 12) <= tris <= req.get("max_tris", 50000), "%d tris" % tris)
    if req.get("require_materials", True):
        chk("materials_assigned", len(mats) > 0, ",".join(sorted(mats)))
    chk("no_loose_vertices", loose == 0, "%d loose" % loose)
    chk("scale_applied", all(abs(c - 1) < 1e-3 for o in meshes for c in o.scale), "")
    rep["ok"] = all(c["ok"] for c in checks)
    json.dump(rep, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()
