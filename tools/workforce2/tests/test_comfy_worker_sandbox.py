"""Sandbox test of app/comfy_worker.process_comfy: stub worker + patched ComfyUI generation (returns a real TRELLIS GLB from the laptop run) + REAL bpy refine.
Software test only, NOT a hardware test. Skipped if the sample GLB or bpy is missing."""
import sys, json, pathlib, tempfile, unittest, subprocess, shutil, os, types
HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "app"))
import comfy, comfy_worker, wfdb
SAMPLE = pathlib.Path(os.environ.get("CS_SAMPLE_GLB", "/tmp/v2/in.glb"))
try: import bpy; HAVE = True
except Exception: HAVE = False

def fake_run_blender(cfg, script, args, timeout, gui=False):
    code = "import sys,runpy;sys.argv=['x','--']+%r;exec(compile(open(%r).read(),'r','exec'),{'__name__':'__main__'})" % ([str(a) for a in args], str(script))
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=timeout); return p.returncode, (p.stdout + p.stderr)[-3000:]

class Ctl:
    def gate(self): return True
    def stop_requested(self): return False

@unittest.skipUnless(SAMPLE.exists() and HAVE, "needs sample GLB and bpy")
class T(unittest.TestCase):
    def test_process_comfy(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); calls = {"free": 0, "unload": 0, "stop": 0, "prompts": []}
        class Srv:
            started_by_us = True
            def __init__(s, *a, **k): pass
            def installed(s): return True
            def start(s, **k): return types.SimpleNamespace(free=lambda: calls.__setitem__("free", calls["free"] + 1), alive=lambda: False)
            def stop(s): calls["stop"] += 1; return "stopped"
        def fake_gen(client, tpl, image, params, out_dir, stage=None, on_submit=None, **k):
            pathlib.Path(out_dir).mkdir(parents=True, exist_ok=True); g = pathlib.Path(out_dir) / "x.glb"; shutil.copy(SAMPLE, g)
            on_submit("pid-%d" % len(calls["prompts"])); calls["prompts"].append(params); stage(node="1", node_class="KSampler", progress="3/12")
            return {"prompt_id": "pid", "template_sha256": "abc", "seconds": 1.0, "peak_vram_mb": 9999, "files": [str(g)]}
        comfy.ComfyServer, comfy.run_generation = Srv, fake_run_blender and fake_gen
        comfy_worker.gpusched.unload_ollama = lambda *a, **k: calls.__setitem__("unload", calls["unload"] + 1) or []
        comfy_worker.gpusched.vram_used_mib = lambda: 1234
        db = wfdb.DB(str(tmp / "t.db")); tid = db.add("rev", "C-1", 1, "h"); stages = []
        w = types.SimpleNamespace(cfg={"comfyui": {"enabled": True, "max_attempts": 2, "candidates": 2, "template": "trellis2_image_to_mesh"}, "ollama_url": "http://127.0.0.1:11435", "blender_timeout_s": 600},
                                  root=tmp, db=db, ctl=Ctl(), log=lambda m: None, stage=lambda *a, **k: stages.append(a[2]), compare=lambda c, r: None)
        sys.modules["worker"] = types.SimpleNamespace(run_blender=fake_run_blender, HERE=HERE / "app")
        c = {"id": "C-1", "revision": 1, "_hash": "h", "name": "x", "_images": ["/nonexistent/ref.png"], "disposable_test": True}
        out = tmp / "out"; out.mkdir()
        comfy_worker.process_comfy(w, {"id": tid, "rev_dir": "rev"}, c, out, "test", 0, [1.4, 2.4, 1.2], 30000, 2)
        row = db.get(tid); self.assertEqual(row["state"], "awaiting_review"); self.assertTrue(row["comfy_prompt_id"])
        rec = json.load(open(tmp / "awaiting_review" / "C-1_r001" / "asset_record.json"))
        self.assertEqual(len(rec["candidates"]), 2); self.assertTrue(all(x["valid"] for x in rec["candidates"]), rec["candidates"])
        self.assertEqual(calls["unload"], 2); self.assertGreaterEqual(calls["free"], 2); self.assertIn("Blender refinement", stages)
        self.assertEqual(calls["prompts"][0]["seed"] + 17, calls["prompts"][1]["seed"])

if __name__ == "__main__": unittest.main()
