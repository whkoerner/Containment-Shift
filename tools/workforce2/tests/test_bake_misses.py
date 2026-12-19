"""Regression (2026-12-19): bake ray misses are MEASURED (island vs hit masks), the ray distance escalates only when needed, missed texels are
filled (never left as black colour / invalid (0,0,0) normals) and >2% residual misses become a `bake_ray_misses` blocker. Real bpy/Cycles bakes.
Context: CS-0009's '~5% black inside islands' turned out to be genuine dark source colour (14% of source vertices near-black), not misses."""
import pathlib, sys, tempfile, unittest
import numpy as np
WF = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(WF / "blender")); sys.path.insert(0, str(WF / "app"))
import bpy, refine


def scene(push):
    """high: unit-ish sphere with vertex colour; low: coarse sphere whose +X half is pushed outward by `push` (fraction of size) -> rays miss there."""
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.5); hi = bpy.context.object
    a = hi.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for i in range(len(hi.data.vertices)): a.data[i].color = (0.8, 0.3, 0.2, 1)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.5); lo = bpy.context.object
    for v in lo.data.vertices:
        if v.co.x > 0.05: v.co *= 1.0 + push
    refine.unwrap_low(lo); return hi, lo


def run(push, size=128):
    hi, lo = scene(push); rep = {}; out = tempfile.mkdtemp(); refine.bake_maps(hi, lo, "Col", size, out, "t", rep, 2)
    nrm = np.array(bpy.data.images["t_normal"].pixels[:]).reshape(size, size, 4)[..., :3]
    isl, _ = refine.bake_hit_masks(hi, lo, size, 0.0, 0.0)
    return rep, nrm, isl


class T(unittest.TestCase):
    def test_no_misses_on_matching_surface(self):
        rep, _, _ = run(0.0); r = rep["bake_rays"]["t"]
        self.assertEqual(r["chosen_scale"], 1); self.assertLess(r["residual_miss_share"], refine.BAKE_MISS_TARGET)

    def test_misses_escalate_then_fill_no_invalid_normals(self):
        rep, nrm, isl = run(0.12); r = rep["bake_rays"]["t"]
        self.assertGreater(r["tried"][0]["miss_share"], refine.BAKE_MISS_TARGET, r)    # default distance really misses
        self.assertGreater(r["chosen_scale"], 1, r)                                     # escalated only because it had to
        self.assertLess(r["tried"][-1]["miss_share"], r["tried"][0]["miss_share"], r)
        self.assertFalse((nrm[isl].sum(-1) < 0.05).any(), "black (invalid) normals left inside islands")

    def test_unreachable_misses_block_approval(self):
        rep, nrm, isl = run(0.8); kinds = [d["kind"] for d in rep.get("defects", [])]
        self.assertIn("bake_ray_misses", kinds); self.assertGreater(sum(rep["bake_rays"]["t"]["filled_texels"].values()), 0)
        self.assertFalse((nrm[isl].sum(-1) < 0.05).any())
        import pipeline
        class J: pass
        j = J(); j.j = {"interpretation": {}, "stages": [{"name": "refine", "status": "done", "outputs": {"dir": "d", "non_manifold_edges_lod0": 0, "defects": rep["defects"]}}]}
        pipeline.gate(j); self.assertTrue(any("bake_ray_misses" in b for b in j.j["verdict"]["blockers"]))


if __name__ == "__main__": unittest.main()
