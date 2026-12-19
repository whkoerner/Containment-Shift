"""Trusted viewer: opens a GLB/FBX read-only in YOUR Blender window (the file on disk is never changed; nothing is saved)."""
import bpy, sys
p = sys.argv[sys.argv.index("--") + 1]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
(bpy.ops.import_scene.gltf if p.lower().endswith(".glb") else bpy.ops.import_scene.fbx)(filepath=p)
for w in bpy.context.window_manager.windows:
    for a in w.screen.areas:
        if a.type == "VIEW_3D":
            with bpy.context.temp_override(window=w, area=a, region=[r for r in a.regions if r.type == "WINDOW"][0]):
                bpy.ops.view3d.view_all()
            a.spaces[0].shading.type = "MATERIAL"
