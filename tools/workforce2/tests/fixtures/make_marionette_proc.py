"""PROCEDURAL stand-in for CS-0003 The Marionette (NOT a generated candidate, NOT production art).
Built from the brief's proportions (2.5 m, thin, arms below the knees, narrow torso, long neck, long 3-segment fingers, backward-bending (digitigrade) legs, slight asymmetry)
with a skin-modifier skeleton graph so the rigging/animation pipeline can be tested on the real proportions before any GPU generation exists.
    blender -b --factory-startup -P make_marionette_proc.py -- out.glb [A|B|C]
Z up, facing -Y, left = +X, feet on Z=0."""
import bpy, bmesh, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; out = a[0]; var = a[1] if len(a) > 1 else "A"
bpy.ops.wm.read_factory_settings(use_empty=True)
V = []; E = []; R = []
def vtx(p, r):
    V.append(tuple(p)); R.append(r if isinstance(r, tuple) else (r, r)); return len(V) - 1
def chain(start, pts, rads):
    prev = start; ids = []
    for p, r in zip(pts, rads):
        i = vtx(p, r); E.append((prev, i)); prev = i; ids.append(i)
    return ids
neck_extra = {"A": 0.0, "B": 0.08, "C": 0.03}[var]; arm_len = {"A": 1.0, "B": 0.95, "C": 1.0}[var]
pel = vtx((0, 0.0, 1.18), (0.09, 0.07))
sp = chain(pel, [(0, -0.005, 1.35), (0, -0.01, 1.52), (0, -0.015, 1.7), (0, -0.02, 1.85)], [(0.085, 0.06), (0.095, 0.065), (0.105, 0.07), (0.10, 0.06)])
chest = sp[-1]
nk = chain(chest, [(0, -0.03, 2.02 + neck_extra * 0.5), (0, -0.05, 2.2 + neck_extra), (0, -0.07, 2.32 + neck_extra)], [0.035, 0.03, 0.035])
hd = chain(nk[-1], [(0, -0.09, 2.38 + neck_extra), (0, -0.09, 2.45 + neck_extra), (0, -0.085, 2.5 + neck_extra)], [(0.07, 0.085), (0.08, 0.095), (0.05, 0.06)])
chin = vtx((0, -0.12, 2.31 + neck_extra), (0.035, 0.03)); E.append((hd[0], chin))
for s in (1, -1):
    asym = 1.0 + (0.05 * s if var == "C" else 0.0)
    hip = vtx((s * 0.09, 0.0, 1.14), 0.05); E.append((pel, hip))
    kn = vtx((s * 0.12, -0.11, 0.72), 0.04); E.append((hip, kn))
    hock = vtx((s * 0.12, 0.10, 0.40), 0.028); E.append((kn, hock))
    foot = vtx((s * 0.12, -0.02, 0.06), 0.03); E.append((hock, foot)); toe = vtx((s * 0.125, -0.20, 0.02), 0.022); E.append((foot, toe))
    cl = vtx((s * 0.15, 0.0, 1.85), 0.03); E.append((chest, cl))
    sh = vtx((s * 0.2, 0.0, 1.83), 0.04); E.append((cl, sh))
    el = vtx((s * 0.30, 0.02, 1.25), 0.03); E.append((sh, el))
    wr = vtx((s * 0.37, -0.04, 0.58 + (1 - arm_len) * 0.3), 0.022); E.append((el, wr))
    palm = vtx((s * 0.385, -0.05, 0.50), (0.03, 0.012)); E.append((wr, palm))
    fan = [(-0.045 * s * -1, -0.06), (0.03 * s, 0.0), (0.0, 0.0), (-0.03 * s, 0.0), (-0.055 * s, 0.0)]
    # five long fingers: segment length ~0.09 m, spread widened so voxel/skin merging does not web them
    for k, (dx) in enumerate([0.06, 0.03, 0.0, -0.03, -0.055]):
        dxx = dx * s; base = (s * 0.385 + dxx * 0.6, -0.05 - (0.03 if k == 0 else 0.0), 0.47)
        L = [0.10, 0.12, 0.11, 0.10, 0.09][k] * (1.1 if var == "B" else 1.0)
        ids = chain(palm, [(base[0] + dxx * 0.4 * i, base[1] - (0.04 * i if k == 0 else 0.0), base[2] - L * i / 3.0 * 1.0 - 0.0) for i in range(1, 4)], [0.011, 0.009, 0.007])
me = bpy.data.meshes.new("Marionette_proc"); me.from_pydata(V, E, []); o = bpy.data.objects.new("Marionette_proc", me); bpy.context.scene.collection.objects.link(o)
bpy.context.view_layer.objects.active = o; o.select_set(True)
sk = o.modifiers.new("Skin", "SKIN"); sk.branch_smoothing = 0.6; sk.use_smooth_shade = True
for i, (rx, ry) in enumerate(R): me.skin_vertices[0].data[i].radius = (rx, ry)
me.skin_vertices[0].data[pel].use_root = True
ss = o.modifiers.new("Sub", "SUBSURF"); ss.levels = 2; ss.render_levels = 2
bpy.ops.object.modifier_apply(modifier="Skin"); bpy.ops.object.modifier_apply(modifier="Sub")
bpy.ops.object.shade_smooth()
zmin = min(v.co.z for v in o.data.vertices); o.location.z -= zmin; bpy.ops.object.transform_apply(location=True)
bb = [v.co for v in o.data.vertices]; print("MARIONETTE dims", [round(max(c[i] for c in bb) - min(c[i] for c in bb), 3) for i in range(3)], "faces", len(o.data.polygons))
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True)
