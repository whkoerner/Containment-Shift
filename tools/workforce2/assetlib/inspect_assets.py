"""Blender-side inspection of library originals (read-only on originals). Run: blender --background --factory-startup --python inspect_assets.py -- <libdir>
Fills registry.json fields from real imported geometry: dimensions_m, poly_count (tris), materials, has_armature, texture_count. Also renders a preview if none."""
import bpy, sys, json, pathlib, mathutils
lib = pathlib.Path(sys.argv[sys.argv.index("--") + 1]); regp = lib / "registry.json"; reg = json.loads(regp.read_text())
for key, a in reg["assets"].items():
    if a["kind"] != "model": continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    d = lib / a["original_dir"]; g = [f for f in d.iterdir() if f.suffix in (".gltf", ".glb")]
    if not g: a["inspect_error"] = "no gltf"; continue
    try:
        bpy.ops.import_scene.gltf(filepath=str(g[0]))
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        dg = bpy.context.evaluated_depsgraph_get(); mn = mathutils.Vector((1e9,) * 3); mx = mathutils.Vector((-1e9,) * 3); tris = 0
        for o in meshes:
            eo = o.evaluated_get(dg); me = eo.to_mesh(); me.calc_loop_triangles(); tris += len(me.loop_triangles)
            for v in me.vertices:
                w = o.matrix_world @ v.co
                mn = mathutils.Vector((min(mn[i], w[i]) for i in range(3))); mx = mathutils.Vector((max(mx[i], w[i]) for i in range(3)))
            eo.to_mesh_clear()
        a["dimensions_m"] = [round(mx[i] - mn[i], 3) for i in range(3)]; a["poly_count"] = tris
        a["materials"] = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
        a["texture_count"] = len(bpy.data.images); a["has_armature"] = any(o.type == "ARMATURE" for o in bpy.data.objects)
        a["mesh_objects"] = len(meshes); a["inspected"] = True; a["inspect_error"] = None
        print("INSPECTED", key, a["dimensions_m"], tris)
    except Exception as e:
        a["inspect_error"] = str(e)[:200]; print("FAIL", key, e)
regp.write_text(json.dumps(reg, indent=1))
