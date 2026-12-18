"""Trusted structured modification of a library original (Method A). NEVER executes model-written code.
blender --background --factory-startup --python modify.py -- request.json outdir
request: {source_gltf, ops:[{op:..., ...}], out_name}
ops: rescale_to_dims{dims:[x,y,z]} | uniform_scale{factor} | tint_material{rgba,strength} | decimate{ratio} | set_pivot_base | corrode{amount}
Writes <out_name>.fbx/.glb/.blend, previews, modify_report.json (with provenance: source file hash is recorded by the caller)."""
import bpy, sys, os, json, pathlib, mathutils, math
SCHEMA = {"uniform_scale": {"factor": (0.05, 20)}, "decimate": {"ratio": (0.05, 1.0)}, "corrode": {"amount": (0.0, 1.0)}, "tint_material": {"strength": (0.0, 1.0)}, "rescale_to_dims": {}, "set_pivot_base": {}}
def validate(ops):
    if not isinstance(ops, list) or not 1 <= len(ops) <= 12: raise ValueError("ops must be a list of 1..12")
    for o in ops:
        if o.get("op") not in SCHEMA: raise ValueError("op not allowed: %r" % o.get("op"))
        for k, (lo, hi) in SCHEMA[o["op"]].items():
            if not (isinstance(o.get(k), (int, float)) and lo <= o[k] <= hi): raise ValueError("%s.%s out of range %s" % (o["op"], k, (lo, hi)))
        if o["op"] == "rescale_to_dims" and not (isinstance(o.get("dims"), list) and len(o["dims"]) == 3 and all(isinstance(v, (int, float)) and 0.02 <= v <= 30 for v in o["dims"])): raise ValueError("rescale_to_dims.dims invalid")
        if o["op"] == "tint_material" and not (isinstance(o.get("rgba"), list) and len(o["rgba"]) == 4 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in o["rgba"])): raise ValueError("tint rgba invalid")
def bounds(meshes):
    dg = bpy.context.evaluated_depsgraph_get(); mn = [1e9] * 3; mx = [-1e9] * 3
    for o in meshes:
        eo = o.evaluated_get(dg); me = eo.to_mesh()
        for v in me.vertices:
            w = o.matrix_world @ v.co
            for i in range(3): mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
        eo.to_mesh_clear()
    return mn, mx
def main():
    a = sys.argv[sys.argv.index("--") + 1:]; req = json.load(open(a[0])); out = pathlib.Path(a[1]); out.mkdir(parents=True, exist_ok=True)
    validate(req["ops"]); bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=req["source_gltf"])
    # rig-preserving: refuse scale-by-dims on armatured assets (would break animation compat); uniform scale of the whole hierarchy is allowed
    has_arm = any(o.type == "ARMATURE" for o in bpy.data.objects)
    roots = [o for o in bpy.data.objects if o.parent is None]
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    # join into a single root empty so transforms act on the whole asset
    root = bpy.data.objects.new("ASSET_ROOT", None); bpy.context.scene.collection.objects.link(root)
    for r in roots: r.parent = root
    bpy.context.view_layer.update()
    log = []
    for o in req["ops"]:
        k = o["op"]
        if k == "uniform_scale": root.scale = [s * o["factor"] for s in root.scale]
        elif k == "rescale_to_dims":
            if has_arm: raise ValueError("rescale_to_dims refused on rigged asset (use uniform_scale to preserve proportions/rig)")
            bpy.context.view_layer.update(); mn, mx = bounds(meshes); cur = [mx[i] - mn[i] for i in range(3)]
            root.scale = [root.scale[i] * (o["dims"][i] / cur[i]) for i in range(3)]
        elif k == "decimate":
            for m in meshes:
                md = m.modifiers.new("dec", "DECIMATE"); md.ratio = o["ratio"]
        elif k == "tint_material" or k == "corrode":
            strength = o.get("strength", o.get("amount")); rgba = o.get("rgba", [0.35, 0.16, 0.06, 1.0])
            for m in meshes:
                for s in m.material_slots:
                    mat = s.material
                    if not mat or not mat.use_nodes: continue
                    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf:
                        base = bsdf.inputs["Base Color"]
                        if not base.is_linked:  # unlinked colour: mix directly
                            c = base.default_value; base.default_value = [c[i] * (1 - strength) + rgba[i] * strength for i in range(4)]
                        else:  # textured: overlay a mix node
                            mix = mat.node_tree.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.inputs[0].default_value = strength; mix.inputs[7].default_value = rgba
                            src = base.links[0].from_socket; mat.node_tree.links.new(src, mix.inputs[6]); mat.node_tree.links.new(mix.outputs[2], base)
                        if k == "corrode": bsdf.inputs["Roughness"].default_value = min(1.0, bsdf.inputs["Roughness"].default_value + 0.3 * strength)
        elif k == "set_pivot_base": pass  # applied after transforms below
        log.append(k)
    bpy.context.view_layer.update()
    # always: ground origin at base centre (project pivot convention), apply transforms
    mn, mx = bounds(meshes); cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    root.location = (root.location[0] - cx, root.location[1] - cy, root.location[2] - mn[2]); bpy.context.view_layer.update()
    mn, mx = bounds(meshes); dims = [round(mx[i] - mn[i], 3) for i in range(3)]
    tris = 0; dg = bpy.context.evaluated_depsgraph_get()
    for m in meshes:
        eo = m.evaluated_get(dg); me = eo.to_mesh(); me.calc_loop_triangles(); tris += len(me.loop_triangles); eo.to_mesh_clear()
    name = req.get("out_name", "modified")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(filepath=str(out / f"{name}.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_ALL", bake_anim=False, add_leaf_bones=False, object_types={"MESH", "ARMATURE", "EMPTY"}, use_mesh_modifiers=True)
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), use_selection=True, export_format="GLB")
    previews = []
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import gen as _gen
        previews = [os.path.basename(p) for p in _gen.render_previews(meshes, str(out), name)]
    except Exception as e:
        previews = ["preview error: %r" % e]
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
    json.dump({"ok": True, "ops": log, "dims_m": dims, "triangles": tris, "rigged": has_arm, "previews": previews}, open(out / "modify_report.json", "w"), indent=1)
    print("MODIFIED", name, dims, tris)
main()
