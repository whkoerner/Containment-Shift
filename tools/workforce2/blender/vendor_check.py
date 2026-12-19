"""Headless proof that Blender can load the vendored quadric decimator through the SAME import path production uses (blender/refine.py).
blender --background --factory-startup --python blender/vendor_check.py -- <out.json>
Builds a dense UV sphere (~64k triangles), decimates it to 5000 with refine.decimate() and records which decimator ran and how close it got.
ok = quadric decimator active AND result within 5% of target. With the fallback (Blender COLLAPSE) ok is false by design, so the health check shows it."""
import bpy, sys, json, pathlib, time, traceback
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
out = pathlib.Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else HERE.parent / "reports" / "vendor-check.json"
R = {"checked": time.strftime("%Y-%m-%dT%H:%M:%S"), "blender": bpy.app.version_string, "python": sys.version.split()[0], "ok": False}
try:
    import refine
    R["decimator"] = refine.DECIMATOR; R["vendor_dir"] = str(refine._VENDOR); R["vendor_dir_exists"] = refine._VENDOR.exists()
    if refine._fs is not None:
        R["module_file"] = refine._fs.__file__; R["version"] = getattr(refine._fs, "__version__", None)
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=1.0); src = bpy.context.active_object
    R["source_tris"] = refine.tri_count(src); R["target_tris"] = 5000
    t = time.time(); d = refine.decimate(src, 5000, "vendor_check_LOD"); R["seconds"] = round(time.time() - t, 3)
    R["result_tris"] = refine.tri_count(d); R["error_rel"] = round(abs(R["result_tris"] - 5000) / 5000, 4)
    R["ok"] = R["decimator"].startswith("quadric") and R["error_rel"] <= 0.05
except Exception as e:
    R["error"] = repr(e); R["traceback"] = traceback.format_exc()
out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(R, indent=1)); print("VENDOR_CHECK", json.dumps(R))
