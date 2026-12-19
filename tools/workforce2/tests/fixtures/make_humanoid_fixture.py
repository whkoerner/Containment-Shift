"""SYNTHETIC rigging test fixture (NOT the Marionette concept): a smooth, single-surface humanoid in a mild A-pose with five-finger hands,
built from capsules/ellipsoids and voxel-remeshed into one watertight mesh. Run inside Blender/bpy:  python make_humanoid_fixture.py out.glb
Z up, feet on z=0, facing -Y, height 1.75 m. Used only to exercise landmark detection, skinning and deformation tests."""
import bpy, bmesh, math, sys
from mathutils import Vector, Matrix

H = 1.75
bpy.ops.wm.read_factory_settings(use_empty=True)
parts = []


def capsule(a, b, ra, rb=None, seg=20):
    a, b = Vector(a), Vector(b); rb = ra if rb is None else rb
    d = b - a; L = d.length
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=ra, radius2=rb, depth=L)
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=12, radius=ra, matrix=Matrix.Translation((0, 0, -L / 2)))
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=12, radius=rb, matrix=Matrix.Translation((0, 0, L / 2)))
    me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("p", me); bpy.context.scene.collection.objects.link(o)
    o.matrix_world = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(); parts.append(o)


def ellipsoid(c, r):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=16, radius=1.0)
    me = bpy.data.meshes.new("e"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("e", me); bpy.context.scene.collection.objects.link(o)
    o.matrix_world = Matrix.Translation(c) @ Matrix.Diagonal((r[0], r[1], r[2], 1)); parts.append(o)


# torso, pelvis, neck, head (+ nose and chin so the head has a facing and a jaw)
ellipsoid((0, 0, 0.98 * H * 0.78 / 0.98 * 0.98), (0.17, 0.10, 0.17))      # chest  z~0.74H
ellipsoid((0, 0, 0.56 * H), (0.15, 0.095, 0.11))                         # pelvis
capsule((0, 0, 0.60 * H), (0, 0, 0.74 * H), 0.12, 0.14)                  # abdomen
capsule((0, 0, 0.84 * H), (0, 0, 0.88 * H), 0.045)                       # neck
ellipsoid((0, 0, 0.935 * H), (0.085, 0.10, 0.11))                        # head
ellipsoid((0, -0.095, 0.915 * H), (0.03, 0.03, 0.045))                   # nose/face front
ellipsoid((0, -0.07, 0.885 * H), (0.045, 0.04, 0.035))                   # chin / jaw
for s in (-1, 1):
    # A-pose arm: shoulder (s*0.19H.. ) -> elbow -> wrist, ~35 deg below horizontal
    sh = Vector((s * 0.20, 0, 0.815 * H)); el = Vector((s * 0.46, 0, 0.73 * H)); wr = Vector((s * 0.71, 0, 0.655 * H))
    capsule(sh, el, 0.042, 0.036); capsule(el, wr, 0.036, 0.028); ellipsoid(sh, (0.055, 0.055, 0.055))
    u = (wr - el).normalized(); palm_end = wr + u * 0.085
    ellipsoid((wr + palm_end) / 2, (0.045, 0.014, 0.04)) if False else capsule(wr, palm_end, 0.024, 0.021)
    side = Vector((0, 1, 0))
    # fingers: thumb (short, angled forward), index, middle, ring, pinky; three phalanges each, slightly spread
    for k, (off, ln, ang) in enumerate([(-0.070, 0.085, -0.60), (-0.036, 0.100, -0.22), (-0.004, 0.108, -0.03), (0.028, 0.100, 0.18), (0.058, 0.080, 0.40)]):
        base = palm_end + side * off * 0.9 + Vector((0, 0, 0))
        d = (u + side * ang * 0.9).normalized() if k else (u + Vector((0, -1, 0)) * 0.9).normalized()
        start = base if k else wr + u * 0.03 + Vector((0, -0.02, 0))
        rad = 0.0095 if k else 0.0115
        p = start
        for seg in range(3):
            q = p + d * (ln / 3.0); capsule(p, q, rad * (1 - 0.06 * seg), rad * (1 - 0.06 * (seg + 1)), seg=10); p = q
    # legs
    hp = Vector((s * 0.085, 0, 0.52 * H)); kn = Vector((s * 0.09, 0.005, 0.285 * H)); an = Vector((s * 0.095, 0.0, 0.045 * H))
    capsule(hp, kn, 0.075, 0.055); capsule(kn, an, 0.055, 0.04); ellipsoid(kn, (0.056, 0.056, 0.056))
    capsule(an + Vector((0, -0.02, -0.01)), an + Vector((0, -0.14, -0.012)), 0.04, 0.032)      # foot (toes toward -Y)
    ellipsoid(an + Vector((0, -0.14, -0.012)), (0.034, 0.03, 0.028))

bpy.ops.object.select_all(action="DESELECT")
for o in parts: o.select_set(True)
for q in parts:
    bpy.context.view_layer.objects.active = q; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
o = bpy.context.view_layer.objects.active
o.data.remesh_voxel_size = 0.0035; o.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.voxel_remesh()
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode="OBJECT")
mn = min((o.matrix_world @ v.co).z for v in o.data.vertices); o.location.z -= mn; bpy.ops.object.transform_apply(location=True)
bpy.ops.object.shade_smooth()
o.name = "SyntheticHumanoidFixture"
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.export_scene.gltf(filepath=out, use_selection=False, export_format="GLB")
print("FIXTURE", len(o.data.polygons), "faces", [round(x, 3) for x in o.dimensions])
