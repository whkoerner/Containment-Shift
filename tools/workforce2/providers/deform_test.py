"""Gate 7 helper: skeleton-agnostic deformation test (runs in Blender / bpy module). Same metrics and LIMITS as blender/rig.py, but
poses are generated from the skeleton itself (no bone-name assumptions), so any provider's rig AND the Studio rig are judged identically.
usage: python deform_test.py rigged.glb out.json [--angle 60]
Each bone that has a parent and a child is rotated about its two local bend axes (+/-); per pose: edge-stretch p99.9, volume ratio, collapsed faces.
Bones are grouped by where their joint sits on the body (fraction of height / side distance), not by name."""
import sys, json, math, numpy as np
import bpy
from mathutils import Euler

LIMITS = {"edge_stretch_p999_max": 1.8, "volume_ratio_min": 0.80, "volume_ratio_max": 1.20, "collapsed_face_pct_max": 0.5}
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, outp = a[0], a[1]; ANGLE = float(a[a.index("--angle") + 1]) if "--angle" in a else 60.0
CORE_ANGLE = float(a[a.index("--core-angle") + 1]) if "--core-angle" in a else ANGLE  # realistic limit for spine/neck/head bones (same budget for every rig)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
ao = next(o for o in bpy.data.objects if o.type == "ARMATURE"); mo = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
me = mo.data; me.calc_loop_triangles()
T = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.int64)
# weld by position (importers split vertices at seams/normals) so edge ratios are not polluted by split edges
def ev():
    dg = bpy.context.evaluated_depsgraph_get(); e = mo.evaluated_get(dg); m = e.to_mesh(); V = np.empty(len(m.vertices) * 3); m.vertices.foreach_get("co", V); e.to_mesh_clear(); return V.reshape(-1, 3)
V0 = ev(); key = np.round(V0 / 1e-5).astype(np.int64); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
Tw = inv[T]; Tw = Tw[(Tw[:, 0] != Tw[:, 1]) & (Tw[:, 1] != Tw[:, 2]) & (Tw[:, 0] != Tw[:, 2])]
E = np.unique(np.sort(np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]), axis=1), axis=0)
def weld(V):
    W = np.zeros((len(first), 3)); W[:] = V[first]; return W
W0 = weld(V0); L0 = np.linalg.norm(W0[E[:, 0]] - W0[E[:, 1]], axis=1); ok = L0 > 1e-6
def vol(W, Tt): return float(np.einsum("ij,ij->i", W[Tt[:, 0]], np.cross(W[Tt[:, 1]], W[Tt[:, 2]])).sum() / 6)
def area(W, Tt): return np.linalg.norm(np.cross(W[Tt[:, 1]] - W[Tt[:, 0]], W[Tt[:, 2]] - W[Tt[:, 0]]), axis=1) / 2
vol0, A0 = vol(W0, Tw), area(W0, Tw)
lo, hi_ = W0.min(0), W0.max(0); up = int(np.argmax(hi_ - lo)); H = hi_[up] - lo[up]; cx = (lo + hi_) / 2
axis_c = np.median(np.array([list(ao.matrix_world @ b.head) for b in ao.pose.bones]), axis=0)  # body axis from the skeleton itself (bbox centre is biased by forward-reaching arms)
_H = np.array([list(ao.matrix_world @ b.head) for b in ao.pose.bones]); side = max((i for i in range(3) if i != up), key=lambda i: np.ptp(_H[:, i]))  # left-right = widest horizontal extent of the skeleton
res = []; bones = [b for b in ao.pose.bones if b.parent and b.children]
for pb in ao.pose.bones: pb.rotation_mode = "XYZ"
for pb in bones:
    head = ao.matrix_world @ pb.head; h = (head[up] - lo[up]) / H
    lateral = abs(head[side] - axis_c[side])  # crude: distance from body axis in the horizontal plane
    reg_ = "core" if (h > 0.78 and lateral < 0.12) or (lateral < 0.1 * H / 2 and 0.45 < h <= 0.78) else "limb"; ang = CORE_ANGLE if reg_ == "core" else ANGLE
    for axis, an in ((0, "X"), (2, "Z")):
        for sgn in (1, -1):
            for q in ao.pose.bones: q.rotation_euler = (0, 0, 0)
            e = [0, 0, 0]; e[axis] = math.radians(ang) * sgn; pb.rotation_euler = Euler(e, "XYZ"); bpy.context.view_layer.update()
            W = weld(ev()); L = np.linalg.norm(W[E[:, 0]] - W[E[:, 1]], axis=1); r = L[ok] / L0[ok]
            col = float(((area(W, Tw) < 0.10 * A0) & (A0 > 1e-10)).mean() * 100); v = vol(W, Tw) / vol0
            p999 = float(np.percentile(r, 99.9)); res.append({"bone": pb.name, "axis": an + ("+" if sgn > 0 else "-"), "height_frac": round(float(h), 3), "lateral_m": round(float(lateral), 3),
                "edge_stretch_p999": round(p999, 3), "volume_ratio": round(v, 3), "collapsed_faces_pct": round(col, 3),
                "pass": bool(p999 <= LIMITS["edge_stretch_p999_max"] and LIMITS["volume_ratio_min"] <= v <= LIMITS["volume_ratio_max"] and col <= LIMITS["collapsed_face_pct_max"])})
def region(r):
    h, l = r["height_frac"], r["lateral_m"]
    return "head/neck" if h > 0.78 and l < 0.12 * 1 else "arm/hand" if l > 0.25 * (H / 2.0) else "leg/foot" if h < 0.5 else "torso/hip"
byreg = {}
for r in res: byreg.setdefault(region(r), []).append(r)
summ = {k: {"poses": len(v), "failed": sum(not x["pass"] for x in v), "worst_stretch_p999": max(x["edge_stretch_p999"] for x in v), "median_stretch_p999": round(float(np.median([x["edge_stretch_p999"] for x in v])), 3)} for k, v in byreg.items()}
tot = len(res); bad = sum(not r["pass"] for r in res)
out = {"file": src, "angle_deg": ANGLE, "core_angle_deg": CORE_ANGLE, "limits": LIMITS, "bones_tested": len(bones), "poses": tot, "failed": bad, "pass_rate": round(1 - bad / tot, 3) if tot else None,
       "welded_vertices": int(len(first)), "edges": int(len(E)), "by_region": summ, "median_stretch_p999": round(float(np.median([r["edge_stretch_p999"] for r in res])), 3), "worst": sorted(res, key=lambda r: -r["edge_stretch_p999"])[:8], "results": res}
json.dump(out, open(outp, "w"), indent=1); print("DEFORM_JSON", json.dumps({k: out[k] for k in ("bones_tested", "poses", "failed", "pass_rate", "median_stretch_p999", "by_region")}))
