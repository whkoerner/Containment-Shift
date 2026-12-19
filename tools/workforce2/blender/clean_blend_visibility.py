"""Non-destructive repair of an existing refine .blend: saves a copy (original untouched) where only LOD0 is visible;
lower LODs and the high-poly source stay in the file, hidden, in named collections. Changes visibility only, never topology.
Usage: python3 clean_blend_visibility.py IN.blend OUT.blend   (bpy module)  -> prints CLEAN_JSON."""
import bpy, json, re, sys
src, out = sys.argv[1], sys.argv[2]
bpy.ops.wm.open_mainfile(filepath=src)
sc = bpy.context.scene; meshes = [o for o in sc.objects if o.type == "MESH"]
before = [o.name for o in meshes if o.visible_get()]
lod0 = [o for o in meshes if o.name.endswith("_LOD0")] or [o for o in meshes if not re.search(r"_LOD[1-9]$|_hi$", o.name)][:1]
if not lod0:
    print("CLEAN_JSON", json.dumps({"ok": False, "error": "no LOD0", "meshes": [o.name for o in meshes]})); raise SystemExit(0)
groups = (("LOD0 (visible)", lod0, False), ("LODs lower (hidden)", [o for o in meshes if re.search(r"_LOD[1-9]$", o.name)], True),
          ("Source high-poly (hidden, preserved)", [o for o in meshes if o.name.endswith("_hi")], True))
for name, objs, hide in groups:
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in sc.collection.children: sc.collection.children.link(c)
    for ob in objs:
        for uc in list(ob.users_collection): uc.objects.unlink(ob)
        c.objects.link(ob); ob.hide_viewport = False; ob.hide_set(hide); ob.hide_render = hide
after = [o.name for o in meshes if o.visible_get()]
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
print("CLEAN_JSON", json.dumps({"ok": after == [lod0[0].name], "visible_before": before, "visible_after": after, "out": out}))
