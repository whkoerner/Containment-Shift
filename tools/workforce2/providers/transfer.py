"""Rig transfer: take a provider's rigged (remeshed, rescaled) GLB and put its skeleton + skin weights onto the ORIGINAL production mesh.
Runs in Blender / bpy.  usage: python transfer.py original.glb rigged.glb out.glb out_report.json
Method: (1) similarity alignment (uniform scale + translation from bounding boxes; verified, not assumed), (2) for every original vertex find the
closest surface point on the provider mesh (BVH), barycentric-interpolate the provider's vertex weights, (3) keep the strongest 4 influences, renormalise,
(4) move the provider armature into original space, bind the original mesh (UVs, materials, normals untouched), export.
Everything measured is written to the report; nothing is approved here (approval is a separate gate)."""
import sys, json, numpy as np
import bpy, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import semantic
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
orig_path, rig_path, out_path, rep_path = a[:4]
bpy.ops.wm.read_factory_settings(use_empty=True)

def import_glb(p):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p); return [o for o in bpy.data.objects if o not in before]

def meshes(objs): return [o for o in objs if o.type == "MESH"]
def bbox(objs):
    P = np.concatenate([np.array([o.matrix_world @ Vector(c) for c in o.bound_box]) for o in objs]); return P.min(0), P.max(0)

O = import_glb(orig_path); R = import_glb(rig_path)
mo = max(meshes(O), key=lambda o: len(o.data.vertices)); mr = max(meshes(R), key=lambda o: len(o.data.vertices))
ar = next(o for o in R if o.type == "ARMATURE")
rep = {"original": orig_path, "rigged": rig_path, "orig_vertices": len(mo.data.vertices), "rig_vertices": len(mr.data.vertices), "bones": len(ar.data.bones)}

# --- 1. alignment (provider output was uniformly rescaled/recentred): bbox of the meshes only
lo0, hi0 = bbox([mo]); lo1, hi1 = bbox([mr]); e0, e1 = hi0 - lo0, hi1 - lo1
ratio = e1 / np.maximum(e0, 1e-9); s = float(np.mean(ratio))
rep["bbox_ratio"] = ratio.round(4).tolist(); rep["uniform_scale"] = bool(ratio.max() / ratio.min() < 1.05); rep["scale"] = round(s, 4)
if not rep["uniform_scale"]: raise SystemExit("TRANSFER_FAIL non-uniform scale between original and provider output %s" % rep["bbox_ratio"])
c0, c1 = (lo0 + hi0) / 2, (lo1 + hi1) / 2
def to_orig(p): return (np.asarray(p) - c1) / s + c0        # provider space -> original space
T = Matrix.Translation(Vector(c0)) @ Matrix.Scale(1 / s, 4) @ Matrix.Translation(Vector(-c1))

# --- 2. weights: nearest surface point + barycentric interpolation
mr.data.calc_loop_triangles()
V1 = np.array([to_orig(mr.matrix_world @ v.co) for v in mr.data.vertices]); tris = np.array([t.vertices[:] for t in mr.data.loop_triangles])
bvh = BVHTree.FromPolygons([Vector(v) for v in V1], [tuple(t) for t in tris])
bones = [b.name for b in ar.data.bones]; gi = {g.index: g.name for g in mr.vertex_groups}; bi = {n: i for i, n in enumerate(bones)}
W1 = np.zeros((len(V1), len(bones)), np.float32)
for v in mr.data.vertices:
    for g in v.groups:
        n = gi.get(g.group)
        if n in bi: W1[v.index, bi[n]] = g.weight
rep["provider_weight_sum_min"] = round(float(W1.sum(1).min()), 4)
tri_of = {}; V0 = np.array([mo.matrix_world @ v.co for v in mo.data.vertices]); n0 = len(V0)
W0 = np.zeros((n0, len(bones)), np.float32); dist = np.zeros(n0)
mr_tris_by_face = {}
# find_nearest returns polygon index; map polygon -> its triangle vertices via loop_triangles
poly_tri = {}
for lt in mr.data.loop_triangles: poly_tri.setdefault(lt.polygon_index, []).append(lt.vertices[:])
for i in range(n0):
    loc, nor, fi, d = bvh.find_nearest(Vector(V0[i]))
    # the BVH was built from triangles, so fi indexes the triangle list
    t = tris[fi]; A, B, C = V1[t[0]], V1[t[1]], V1[t[2]]
    w = np.array(__import__("mathutils").geometry.barycentric_transform(loc, Vector(A), Vector(B), Vector(C), Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))))
    w = np.clip(w, 0, None); w = w / max(w.sum(), 1e-9)
    W0[i] = w[0] * W1[t[0]] + w[1] * W1[t[1]] + w[2] * W1[t[2]]; dist[i] = d
H = float((hi0 - lo0).max()); rep["correspondence_dist_rel_height"] = {"median": round(float(np.median(dist) / H), 5), "p99": round(float(np.percentile(dist, 99) / H), 5), "max": round(float(dist.max() / H), 5)}
# top-4 + renormalise
for i in range(n0):
    r = W0[i]; idx = np.argsort(-r)[:4]; k = np.zeros_like(r); k[idx] = r[idx]; sm = k.sum()
    W0[i] = k / sm if sm > 1e-9 else k
unw = int((W0.sum(1) < 0.5).sum()); rep["original_vertices_without_weights"] = unw
rep["influences_per_vertex_mean"] = round(float((W0 > 0).sum(1).mean()), 2)

# --- 3. armature into original space, bind original mesh (keeps UV / materials / normals)
bpy.context.view_layer.objects.active = ar
for o in bpy.data.objects: o.select_set(False)
ar.select_set(True); bpy.ops.object.mode_set(mode="OBJECT")
for o in R:
    if o.type == "MESH": bpy.data.objects.remove(o, do_unlink=True)   # drop the remeshed provider mesh
ar.parent = None
ar.matrix_world = T @ ar.matrix_world
bpy.context.view_layer.update(); ar.select_set(True); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
sem = semantic.identify({b.name: {"parent": b.parent.name if b.parent else None, "head": tuple(ar.matrix_world @ b.head_local), "tail": tuple(ar.matrix_world @ b.tail_local)} for b in ar.data.bones})
rep["semantic"] = {k: sem[k] for k in ("confidence", "side_confidence", "notes", "unity_humanoid", "unity_humanoid_missing")}; rep["bone_names"] = sem["names"]
rename = os.environ.get("CS_SEMANTIC_NAMES", "1") == "1" and sem["confidence"] >= 0.6   # low confidence keeps provider names (never guess)
if rename:
    bpy.ops.object.mode_set(mode="EDIT") if bpy.context.object and bpy.context.object.mode != "EDIT" else None
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in ar.data.bones: b.name = sem["names"][b.name]
    bones = [sem["names"][n] for n in bones]; W0 = W0   # column order unchanged
rep["renamed"] = bool(rename)
for g in list(mo.vertex_groups): mo.vertex_groups.remove(g)
vg = [mo.vertex_groups.new(name=n) for n in bones]
for j, n in enumerate(bones):
    for i in np.where(W0[:, j] > 1e-4)[0]: vg[j].add([int(i)], float(W0[i, j]), "REPLACE")
for m in list(mo.modifiers):
    if m.type == "ARMATURE": mo.modifiers.remove(m)
md = mo.modifiers.new("Armature", "ARMATURE"); md.object = ar; mo.parent = ar; mo.matrix_parent_inverse = ar.matrix_world.inverted()
rep["joints_without_weight_on_original"] = [bones[j] for j in range(len(bones)) if W0[:, j].max() < 1e-3]
rep["materials"] = [m.name for m in mo.data.materials]; rep["uv_layers"] = [u.name for u in mo.data.uv_layers]

# --- 4. export
for o in bpy.data.objects: o.select_set(False)
bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", export_skins=True, export_texcoords=True, export_materials="EXPORT", export_image_format="AUTO")
rep["output"] = out_path; json.dump(rep, open(rep_path, "w"), indent=1); print("TRANSFER_JSON", json.dumps(rep))
