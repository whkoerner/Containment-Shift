"""Regression: Blender LOD visibility + per-LOD texture association (P0). Runs refine.py (bpy) on a small fixture."""
import json, os, pathlib, subprocess, sys, tempfile, unittest
WF = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(WF / "app"))
MK = '''import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.5); o = bpy.context.object
a = o.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
for i, v in enumerate(o.data.vertices): a.data[i].color = (0.5 + 0.5 * (v.co.x > 0), 0.4, 0.2, 1)
bpy.ops.export_scene.gltf(filepath=%r, export_format="GLB")'''

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = pathlib.Path(tempfile.mkdtemp()); src = cls.d / "src.glb"
        (cls.d / "mk.py").write_text(MK % str(src)); subprocess.run([sys.executable, str(cls.d / "mk.py")], capture_output=True)
        (cls.d / "req.json").write_text(json.dumps({"source_glb": str(src), "out_name": "fx", "max_tris": 3000, "texture_size": 256}))
        subprocess.run([sys.executable, str(WF / "blender" / "refine.py"), "--", str(cls.d / "req.json"), str(cls.d / "out")], capture_output=True, env=dict(os.environ, CS_BAKE_AO="1"))
        cls.rep = json.loads((cls.d / "out" / "refine_report.json").read_text())

    def test_only_lod0_visible_lower_lods_and_source_preserved(self):
        b = self.rep["blend_state"]; self.assertTrue(b["ok"]); self.assertEqual(b["visible_meshes"], ["fx_LOD0"]); self.assertEqual(b["hidden_lods"], ["fx_LOD1", "fx_LOD2"]); self.assertEqual(b["source"], "fx_hi")

    def test_lower_lod_textures_never_larger_than_lod0(self):
        for l in self.rep["lods"]: self.assertLessEqual(l["texture_size"], 256)

    def test_each_lod_staged_with_its_own_maps(self):
        import unity_bridge
        spec, files = unity_bridge._collect({"id": "fx", "name": "fx", "status": "t", "kind": "candidate", "path": str(self.d / "out")})
        self.assertEqual(len(spec["models"]), 3); self.assertEqual(len(spec["lod_maps"]), 3)
        for i, m in enumerate(spec["lod_maps"]):
            for k in ("basecolor", "normal", "ao", "metallic_smoothness"): self.assertEqual(m[k], "fx_LOD%d_%s.png" % (i, k))

    def test_clean_existing_blend_is_non_destructive(self):
        out = self.d / "clean.blend"; r = subprocess.run([sys.executable, str(WF / "blender" / "clean_blend_visibility.py"), str(self.d / "out" / "fx.blend"), str(out)], capture_output=True, text=True)
        line = [l for l in r.stdout.splitlines() if l.startswith("CLEAN_JSON")][0]; j = json.loads(line[11:])
        self.assertTrue(j["ok"]); self.assertTrue(out.exists()); self.assertTrue((self.d / "out" / "fx.blend").exists())

if __name__ == "__main__": unittest.main()
