"""SOFTWARE test (Linux sandbox, bpy wheel, FAKE LLM). Exercises the Asset Studio HTTP API against the REAL worker code, task DB,
approval checks, trusted Blender generators and validation. Not a Windows/hardware/Ollama test.
    python tests/test_studio_sandbox.py"""
import sys, os, json, time, tempfile, pathlib, threading, urllib.request, unittest, io, zipfile, shutil

HERE = pathlib.Path(__file__).resolve().parent; WF = HERE.parent
TMP = pathlib.Path(tempfile.mkdtemp()); PORT = 18765
cfg = json.load(open(WF / "config.json"))
shim = TMP / "blender_shim.sh"; shim.write_text('#!/bin/sh\nSCRIPT="$4"; shift 4\nexec python3 "$SCRIPT" "$@"\n'); shim.chmod(0o755)
cfg.update(workspace=str(TMP / "prod"), concepts_root=str(TMP / "prod/Concepts"), blender_exe=str(shim), max_hours=1, blender_timeout_s=200, candidate_variants=2,
           library_root=str(TMP / "nolib"), limits={"gpu_temp_pause_c": 87, "min_free_ram_mb": 1500, "min_free_disk_gb": 5, "max_vram_mib": 11800})
(TMP / "prod").mkdir(); json.dump(cfg, open(TMP / "config.json", "w"))
os.environ["STUDIO_CONFIG"] = str(TMP / "config.json"); os.environ["STUDIO_PORT"] = str(PORT)
sys.path.insert(0, str(WF / "studio")); sys.path.insert(0, str(WF / "app")); sys.path.insert(0, str(HERE))
import server, worker, concepts  # noqa
from test_worker_sandbox import FakeLLM, GOOD, spec  # noqa

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
srv = server.ThreadingHTTPServer(("127.0.0.1", PORT), server.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:%d" % PORT


def call(path, body=None, raw=None, token=True, headers=None):
    h = {"X-Studio-Token": server.TOKEN} if token else {}
    h.update(headers or {})
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if body is not None: h["Content-Type"] = "application/json"
    req = urllib.request.Request(B + path, data=data, headers=h, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


class T(unittest.TestCase):
    def test_1_security(self):
        self.assertEqual(call("/api/state", token=False)[0], 401)
        self.assertEqual(call("/api/state", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(call("/file?p=/etc/passwd")[0], 404)

    def test_2_import_group_create_edit_approve(self):
        b = "batchA"
        for n in ("pump_front.png", "pump_side.png", "pump_rear.png", "tank.png"): self.assertEqual(call("/api/upload?batch=%s&path=%s" % (b, n), raw=PNG)[0], 200)
        call("/api/upload?batch=%s&path=pump.md" % b, raw=b"A coolant pump. 1.2 m wide.")
        self.assertEqual(call("/api/upload?batch=%s&path=evil.exe" % b, raw=b"MZ")[0], 400)
        self.assertEqual(call("/api/upload?batch=%s&path=fake.png" % b, raw=b"not an image")[0], 400)
        st, g = call("/api/inbox/suggest", {"batch": b, "mode": "auto"})
        groups = sorted(sorted(x["files"]) for x in g["groups"])
        self.assertIn(["pump.md", "pump_front.png", "pump_rear.png", "pump_side.png"], groups, g)   # 3 views of one asset + its description
        self.assertIn(["tank.png"], groups)
        st, g1 = call("/api/inbox/suggest", {"batch": b, "mode": "one"}); self.assertEqual(len(g1["groups"]), 1)
        st, g2 = call("/api/inbox/suggest", {"batch": b, "mode": "independent"}); self.assertEqual(len([x for x in g2["groups"] if any(f.endswith(".png") for f in x["files"])]), 4)
        st, r = call("/api/concepts/create", {"batch": b, "groups": [dict(x, name="") for x in g["groups"]]})
        self.assertEqual(len(r["created"]), 2)
        pump = [c for c in r["created"] if True]
        st, cs = call("/api/concepts")
        p = [c for c in cs if len(c["images"]) == 3][0]
        self.assertFalse(p["eligible"]); self.assertIn("missing fields", p["eligibility"])        # no category yet: never invented
        # owner edits
        st, s = call("/api/concepts/save", {"rev_dir": p["rev_dir"], "fields": {"name": "Coolant Pump", "category": "machinery", "dimensions_m": {"x": 1.195, "y": 1.6, "z": "1.195"}}})
        self.assertTrue(s["ok"], s)
        st, s = call("/api/concepts/save", {"rev_dir": p["rev_dir"], "fields": {"dimensions_m": {"x": 1, "y": "", "z": ""}}}); self.assertFalse(s["ok"])
        # unauthorized: not eligible, and wrong typed id refused
        st, v = call("/api/concept?rev_dir=" + urllib.request.quote(p["rev_dir"])); self.assertIn("no approval", v["eligibility"])
        self.assertEqual(call("/api/concepts/approve", {"items": [{"rev_dir": p["rev_dir"], "typed": "WRONG"}]})[0], 400)
        st, a = call("/api/concepts/approve", {"items": [{"rev_dir": p["rev_dir"], "typed": p["id"]}]}); self.assertEqual(st, 200, a)
        st, v = call("/api/concept?rev_dir=" + urllib.request.quote(p["rev_dir"])); self.assertTrue(v["eligible"]); self.assertEqual(v["status"], "Approved for production")
        # editing an approved revision creates a new one that is NOT approved
        st, s = call("/api/concepts/save", {"rev_dir": p["rev_dir"], "fields": {"backstory": "Old pump."}})
        self.assertNotEqual(s["rev_dir"], p["rev_dir"]); st, v2 = call("/api/concept?rev_dir=" + urllib.request.quote(s["rev_dir"])); self.assertFalse(v2["eligible"])
        # batch approval needs the typed phrase
        tank = [c for c in cs if len(c["images"]) == 1][0]
        call("/api/concepts/save", {"rev_dir": tank["rev_dir"], "fields": {"category": "machinery"}})
        self.assertEqual(call("/api/concepts/approve", {"items": [{"rev_dir": s["rev_dir"]}, {"rev_dir": tank["rev_dir"]}], "confirm": "yes"})[0], 400)
        st, a = call("/api/concepts/approve", {"items": [{"rev_dir": s["rev_dir"]}, {"rev_dir": tank["rev_dir"]}], "confirm": "APPROVE 2"}); self.assertEqual(len(a["approved"]), 2)
        # reject removes eligibility even after approval
        call("/api/concepts/decision", {"rev_dir": tank["rev_dir"], "decision": "rejected", "note": "not needed"})
        st, v = call("/api/concept?rev_dir=" + urllib.request.quote(tank["rev_dir"])); self.assertFalse(v["eligible"]); self.assertEqual(v["status"], "Rejected")
        T.pump_rev = s["rev_dir"]

    def test_3_zip_and_crop(self):
        bio = io.BytesIO(); z = zipfile.ZipFile(bio, "w"); z.writestr("pkg/concept.json", json.dumps({"name": "Valve", "category": "machinery", "dimensions_m": {"x": 1, "y": 1, "z": 1}, "description": "A valve."}))
        z.writestr("pkg/valve.png", PNG); z.writestr("../escape.png", PNG); z.close()
        st, r = call("/api/upload?batch=zipb&path=valve.zip", raw=bio.getvalue()); self.assertEqual(st, 200, r)
        self.assertFalse((TMP / "prod/Inbox/escape.png").exists())
        st, g = call("/api/inbox/suggest", {"batch": "zipb", "mode": "auto"})
        st, r = call("/api/concepts/create", {"batch": "zipb", "groups": g["groups"]})
        st, cs = call("/api/concepts"); v = [c for c in cs if c["concept"].get("name") == "Valve"][0]
        self.assertEqual(v["concept"]["dimensions_m"]["x"], 1); self.assertIn("A valve.", v["description"])
        st, r = call("/api/concepts/crop?rev_dir=%s&mode=new" % urllib.request.quote(v["rev_dir"]), raw=PNG); self.assertEqual(st, 200, r)
        st, r2 = call("/api/concepts/crop?rev_dir=%s&mode=add" % urllib.request.quote(v["rev_dir"]), raw=PNG); self.assertEqual(r2["added"], "clean_ref_01.png")
        orig = pathlib.Path(v["rev_dir"]) / "valve.png"; self.assertEqual(orig.read_bytes(), PNG)   # original unchanged

    def test_4_settings_bounds(self):
        st, r = call("/api/settings", {"limits": {"gpu_temp_pause_c": 99}}); self.assertEqual(st, 400)
        st, r = call("/api/settings", {"limits": {"min_free_ram_mb": 100}}); self.assertEqual(st, 400)
        st, r = call("/api/settings", {"candidate_variants": 2, "view_mode": "preview", "limits": {"gpu_temp_pause_c": 80}}); self.assertEqual(st, 200)
        st, r = call("/api/settings", {"engine": "rm -rf"}); self.assertEqual(st, 400)
        st, r = call("/api/settings", {"engine": "comfy_i2m"}); self.assertEqual(st, 200); self.assertEqual(r["config"]["engine"], "comfy_i2m")
        st, r = call("/api/settings", {"engine": "auto"}); self.assertEqual(st, 200)
        st, r = call("/api/monitor"); self.assertIn("comfyui", r); self.assertEqual(r["comfyui"]["engine"], "auto")
        st, r = call("/api/comfy", {"action": "open"}); self.assertFalse(r.get("ok"))  # not installed in the sandbox
        self.assertEqual(json.load(open(TMP / "config.json"))["limits"]["gpu_temp_pause_c"], 80)

    def test_5_production_gallery_corrections_queue(self):
        c = server.cfg(); c["exit_when_queue_empty"] = True
        # fake LLM drives the REAL worker: pump approved, practice concept, rejected tank skipped
        mk = pathlib.Path(c["concepts_root"]) / "TEST-PRACTICE" / "revision-001"; mk.mkdir(parents=True)
        json.dump({"id": "TEST-PRACTICE", "revision": 1, "name": "Practice wall", "category": "machinery", "disposable_test": True, "dimensions_m": {"x": 1.195, "y": 1.6, "z": 1.195}}, open(mk / "concept.json", "w"))
        llm = FakeLLM([spec(GOOD)] * 6)
        w = worker.Worker(c, llm=llm, log=lambda m: print("  LOG", m)); w.run(once=False)
        st, tasks = call("/api/tasks"); states = {t["concept_id"]: t["state"] for t in tasks}
        self.assertEqual(states.get("TEST-PRACTICE"), "awaiting_review", tasks)
        self.assertEqual(sum(1 for t in tasks if t["state"] == "awaiting_review"), 2, tasks)         # approved pump r2 + practice; unapproved valve refused
        self.assertTrue(any("no approval.json" in (t["error"] or "") for t in tasks))
        self.assertTrue(any("rejected: owner decision" in (t["error"] or "") for t in tasks))
        st, gal = call("/api/gallery"); self.assertEqual(len(gal), 2)
        prac = [g for g in gal if g["practice"]]; self.assertEqual(len(prac), 1)
        g0 = prac[0]; self.assertEqual(len(g0["candidates"]), 2)
        for v in ("front", "side", "rear", "three_quarter"): self.assertIn(v, g0["candidates"][0]["renders"])
        self.assertTrue(all(cd["valid"] for cd in g0["candidates"]))
        # status.json and persistent supervisor package
        self.assertEqual(json.load(open(TMP / "prod/control/status.json"))["stage"], "stopped")
        server.claude_cli = lambda: None   # exercise the no-CLI fallback regardless of this sandbox
        st, sup = call("/api/supervisor"); self.assertGreaterEqual(len(sup["packages"]), 1); self.assertFalse(sup["available"])
        st, rn = call("/api/supervisor", {"action": "review_now"}); self.assertEqual(rn["status"], "awaiting_supervisor_review")
        # correction (permitted) and creative (refused) and regenerate
        call("/api/gallery/correct", {"item": g0["item"], "candidate": "candidate_1", "feedback": "more worn"})
        call("/api/gallery/correct", {"item": g0["item"], "candidate": "candidate_1", "feedback": "add a second motor"})
        call("/api/gallery/regenerate", {"item": g0["item"], "candidate": "candidate_2"})
        worn = dict(GOOD, wear=0.9)
        class LLM2(FakeLLM):
            def chat_json(s, model, messages, schema, images=None, tries=2, temperature=0.2):
                if "permitted" in schema.get("required", []):
                    m = messages[-1]["content"]
                    return {"permitted": "second motor" not in m, "reason": "new component" if "second motor" in m else "wear only", "params": worn}
                return super().chat_json(model, messages, schema, images, tries, temperature)
        w2 = worker.Worker(c, llm=LLM2([spec(GOOD)] * 3), log=lambda m: print("  LOG", m)); w2.run(once=False)
        st, tasks = call("/api/tasks"); f = [t for t in tasks if t["kind"] in ("correction", "regenerate")]
        self.assertEqual(sorted(t["state"] for t in f), ["awaiting_review", "awaiting_review", "blocked"], f)
        self.assertTrue(any("new approved concept revision" in (t["error"] or "") for t in f))
        st, gal = call("/api/gallery"); g0 = [g for g in gal if g["item"] == g0["item"]][0]
        self.assertEqual(len(g0["candidates"]), 4); self.assertEqual(g0["candidates"][2]["params"]["wear"], 0.9)
        # owner accept -> task completed; queue ops
        st, r = call("/api/gallery/decision", {"item": g0["item"], "candidate": "candidate_1", "decision": "accept"})
        st, tasks = call("/api/tasks"); self.assertEqual([t for t in tasks if t["concept_id"] == "TEST-PRACTICE" and t["kind"] == "produce"][0]["state"], "completed")
        failed = [t for t in tasks if t["state"] == "blocked"][0]
        st, r = call("/api/queue", {"op": "retry", "ids": [failed["id"]]}); self.assertTrue(r["results"][0][1])
        st, r = call("/api/queue", {"op": "hold", "ids": [failed["id"]]}); self.assertEqual(r["results"][0][2], "held")
        st, r = call("/api/queue", {"op": "remove", "ids": [failed["id"]]}); self.assertEqual(r["results"][0][2], "cancelled")
        st, r = call("/api/queue", {"op": "hold", "ids": [failed["id"]]}); self.assertFalse(r["results"][0][1])
        # new creative revision requires approval
        st, nr = call("/api/gallery/new_revision", {"item": g0["item"], "feedback": "two motors"}); self.assertIn("revision-002", nr["rev_dir"])

    def test_6_controls_without_worker(self):
        st, r = call("/api/worker", {"action": "pause"}); self.assertTrue((TMP / "prod/control/PAUSE").exists())
        st, r = call("/api/worker", {"action": "resume"}); self.assertFalse((TMP / "prod/control/PAUSE").exists())
        st, r = call("/api/state"); self.assertEqual(r["worker"]["state"], "stopped")
        st, r = call("/api/setup"); self.assertTrue(any(x["name"] == "Task database" and x["ok"] for x in r))

    def test_7_outputs_access(self):
        st, rows = call("/api/outputs"); self.assertEqual(st, 200); self.assertTrue(rows)
        withdir = [r for r in rows if r["outdir"]]; self.assertTrue(withdir)
        st, o = call("/api/outputs/task?id=%d" % withdir[0]["id"]); self.assertEqual(st, 200, o)
        self.assertTrue(o["runs"] and o["runs"][0]["attempts"], o)
        a = o["runs"][0]["attempts"][0]; self.assertTrue(a["blends"] or a["refined_meshes"] or a["previews"], a)
        # a failed task with no outputs is still listed and readable
        st, o2 = call("/api/outputs/task?id=%d" % rows[-1]["id"]); self.assertEqual(st, 200)
        # repair requests are refused outside the workspace and for unknown candidates
        st, r = call("/api/outputs/repair", {"candidate_dir": "C:/Windows"}); self.assertNotEqual(st, 200)
        st, r = call("/api/open", {"kind": "mesh", "path": "/etc/passwd"}); self.assertNotEqual(st, 200)


    def test_9_reprocess_source_api(self):
        src = pathlib.Path(cfg["workspace"]) / "output" / "X-1" / "gen.glb"; src.parent.mkdir(parents=True, exist_ok=True); src.write_bytes(b"glTF")
        st, r = call("/api/jobs/reprocess_source", {"source_glb": str(src), "category": "major_creature", "asset_id": "X-1", "decimator": "fallback"})
        self.assertEqual(st, 200, r); self.assertTrue(r["forced_fallback_decimator"])
        self.assertIn(["generate3d", "done"], r["stages"]); self.assertIn(["concept", "done"], r["stages"]); self.assertIn(["refine", "pending"], r["stages"])
        outside = TMP / "outside.glb"; outside.write_bytes(b"glTF")
        self.assertEqual(call("/api/jobs/reprocess_source", {"source_glb": str(outside)})[0], 400)   # never outside the production workspace
        self.assertEqual(call("/api/jobs/reprocess_source", {"source_glb": str(src)}, token=False)[0], 401)

    def test_8_equipment_brief_through_api_to_library(self):
        """Studio API: a written flashlight request is interpreted as equipment, the job (run in-process with the Blender shim) registers an awaiting_review entry that /api/gallery lists;
        a category override that does not fit is refused; unsupported features are named. (SANDBOX API test - not the installed UI.)"""
        import pipeline, subprocess as sp
        launched = []
        real = server.subprocess.Popen; server.subprocess.Popen = lambda *a, **k: launched.append(a) or type("P", (), {"pid": 1})()
        try:
            st, r = call("/api/jobs/submit_brief", {"brief": "Create a rugged industrial flashlight with a rechargeable battery and glass lens."})
            self.assertEqual(st, 200, r); self.assertEqual(r["interpretation"]["workflow"], "equipment")
            feats = {f["feature"]: f["status"] for f in r["interpretation"]["equipment"]["features"]}; self.assertEqual(feats.get("rechargeable"), "supported"); self.assertEqual(feats.get("glass"), "supported")
            st2, r2 = call("/api/jobs/submit_brief", {"brief": "A slimy tentacled monster that crawls", "category_override": "equipment"}); self.assertEqual(st2, 400)
        finally: server.subprocess.Popen = real
        j = pipeline.run(r["dir"], cfg); self.assertEqual(j.j["state"], "completed"); self.assertTrue(j.j["verdict"]["technical_qa_passed"])
        st3, g = call("/api/gallery"); items = g if isinstance(g, list) else g.get("items", g); self.assertTrue(any(i["record"].get("family") == "flashlight" and i["candidates"][0]["valid"] for i in items), "flashlight must appear in the library")
        self.assertFalse(any("glass" in n and "unsupported" in n for n in j.j["verdict"]["notes"]), "glass lens is supported now")

if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
