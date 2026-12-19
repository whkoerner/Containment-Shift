"""Regression: the decimation guard (refine.lod_guards) flags a LOD whose achieved triangle count exceeds target by more than DECIMATION_TOLERANCE,
and the quadric decimator meets targets. Real bpy meshes (sandbox bpy wheel), no fakes. CS-0010 (2026-12-19): a 24.6% collapse overshoot passed at the old 1.25."""
import pathlib, sys, unittest
WF = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(WF / "blender"))
import bpy, refine


def sphere():
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64); return bpy.context.object


class T(unittest.TestCase):
    def guard(self, achieved, target):
        o = sphere(); rep = {}; info = {"name": "x_LOD1", "triangles": achieved, "target_triangles": target, "sharp_edges": 0}
        refine.lod_guards(o, info, rep); return [d["kind"] for d in rep.get("defects", [])]

    def test_tolerance_is_tight(self):
        self.assertLessEqual(refine.DECIMATION_TOLERANCE, 1.10)

    def test_cs0010_collapse_overshoot_is_now_flagged(self):
        self.assertIn("decimation_stalled", self.guard(22425, 17999))

    def test_on_target_is_not_flagged(self):
        self.assertNotIn("decimation_stalled", self.guard(17998, 18000))

    def test_quadric_meets_target_when_available(self):
        if refine._fs is None: self.skipTest("fast-simplification not installed in this interpreter")
        o = sphere(); n = refine.tri_count(o); d = refine.decimate(o, n // 10, "q")
        self.assertLessEqual(abs(refine.tri_count(d) - n // 10), max(2, n // 1000))


if __name__ == "__main__": unittest.main()
