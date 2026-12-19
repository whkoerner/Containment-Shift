"""Regression (2026-12-19, CS-0010 in Unity: lower LODs progressively darker/mottled): AO must not depend on the LOD. Real bpy/Cycles bake.
Before the fix a bumpy convex sphere gave AO 0.79/0.40/0.24 for LOD0/1/2; after it ~0.77/0.76/0.74. Also covers a source without vertex colours."""
import pathlib, random, sys, tempfile, unittest
import numpy as np
WF = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(WF / "blender"))
import bpy, refine


def scene(with_colour=True):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=0.5); hi = bpy.context.object
    random.seed(1)
    for v in hi.data.vertices: v.co *= 1.0 + 0.06 * random.random()
    if with_colour:
        a = hi.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for i in range(len(hi.data.vertices)): a.data[i].color = (0.9, 0.9, 0.9, 1)
    return hi


def ao_means(hi, attr, lods=(4000, 1000, 250), size=128):
    out = tempfile.mkdtemp(); res = []
    for k, tris in enumerate(lods):
        lo = refine.decimate(hi, tris, "lo%d" % k); refine.unwrap_low(lo); rep = {}
        refine.bake_maps(hi, lo, attr, size, out, "lo%d" % k, rep, 2)
        A = np.array(bpy.data.images["lo%d_ao" % k].pixels[:]).reshape(size, size, 4)[..., 0]
        cov = np.array(bpy.data.images["lo%d_basecolor" % k].pixels[:]).reshape(size, size, 4)[..., :3].sum(-1) > 0.05
        res.append(float(A[cov].mean()) if cov.any() else float(A.mean()))
    return res, rep


class T(unittest.TestCase):
    def test_ao_is_lod_independent(self):
        m, rep = ao_means(scene(), "Col")
        self.assertGreater(min(m), 0.6, m); self.assertLess(max(m) - min(m), 0.1, m)
        self.assertIn("high-poly vertex AO", rep["ao_source"]["method"])

    def test_source_without_vertex_colours_still_bakes_ao(self):
        m, rep = ao_means(scene(False), None, lods=(1000,))
        self.assertNotIn("pbr_extra_errors", rep); self.assertGreater(m[0], 0.6)


if __name__ == "__main__": unittest.main()
