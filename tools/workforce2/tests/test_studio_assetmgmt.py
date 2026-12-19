"""SOFTWARE test (Linux sandbox, FAKE LLM): Asset lifecycle/storage features through the real Studio HTTP API, with disposable data only."""
import sys, os, json, time, tempfile, pathlib, threading, urllib.request, unittest

HERE = pathlib.Path(__file__).resolve().parent; WF = HERE.parent
TMP = pathlib.Path(tempfile.mkdtemp()); PORT = 18766
cfg = json.load(open(WF / "config.json"))
cfg.update(workspace=str(TMP / "prod"), concepts_root=str(TMP / "prod/Concepts"), library_root=str(TMP / "nolib"), limits={"gpu_temp_pause_c": 87, "min_free_ram_mb": 1500, "min_free_disk_gb": 0, "max_vram_mib": 11800})
(TMP / "prod").mkdir(); json.dump(cfg, open(TMP / "config.json", "w"))
os.environ["STUDIO_CONFIG"] = str(TMP / "config.json"); os.environ["STUDIO_PORT"] = str(PORT)
sys.path.insert(0, str(WF / "studio")); sys.path.insert(0, str(WF / "app"))
import server  # noqa
CALLS = []
server.ensure_private_ollama = lambda: (True, "fake")


def fake_ollama(model, prompt, schema, images, timeout=600):
    CALLS.append({"model": model, "images": len(images), "prompt": prompt})
    cat = "Creature (Hostile)" if "creature" in prompt.lower() else "Industrial machinery"
    return {"concept_name": "Test Thing", "asset_category": cat, "visible_text": "", "visual_characteristics": [], "required_features": ["a", "b"], "materials": ["steel"], "dimensions_m": {"x": 1.0, "y": 1.0, "z": 2.0},
            "conflicts": [], "unclear": [], "views_present": [], "multiple_distinct_assets": False, "animations_requested": ["walk"], "articulation": {"jaw": True}}


server.ollama_json = fake_ollama
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
srv = server.ThreadingHTTPServer(("127.0.0.1", PORT), server.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:%d" % PORT


def call(path, body=None, raw=None):
    h = {"X-Studio-Token": server.TOKEN}; data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if body is not None: h["Content-Type"] = "application/json"
    req = urllib.request.Request(B + path, data=data, headers=h, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")


def make(batch, files, name, disposable=True):
    for fn, data in files: assert call("/api/upload?batch=%s&path=%s" % (batch, fn), raw=data)[0] == 200
    st, r = call("/api/concepts/create", {"batch": batch, "groups": [{"files": [f for f, _ in files], "name": name, "disposable": disposable}]}); assert st == 200, r
    return r["created"][0]


def waitjob(jid):
    for _ in range(100):
        st, j = call("/api/job?id=" + jid)
        if j["status"] != "running": return j
        time.sleep(0.1)


class T(unittest.TestCase):
    def test_1_text_only_and_combined_interpretation(self):
        c = make("txt1", [("spec.txt", b"The Gaunt Hound is a hostile creature, 2 m tall, with a hinged jaw. Needs walk and attack animations.")], "")
        st, r = call("/api/concepts/extract", {"rev_dir": c["rev_dir"]}); j = waitjob(r["job"])
        self.assertEqual(j["status"], "done", j); self.assertEqual(j["result"]["input"], "text only")
        self.assertEqual(CALLS[-1]["images"], 0); self.assertEqual(CALLS[-1]["model"], server.cfg()["models"]["planner"])
        self.assertEqual(j["result"]["result"]["category_class"], "organic_creature")
        c2 = make("txt2", [("pump.md", b"A coolant pump, 1.2 m wide."), ("pump.png", PNG)], "")
        st, r = call("/api/concepts/extract", {"rev_dir": c2["rev_dir"]}); j = waitjob(r["job"])
        self.assertEqual(j["status"], "done"); self.assertEqual(j["result"]["input"], "text + 1 image(s)"); self.assertEqual(CALLS[-1]["images"], 1); self.assertEqual(CALLS[-1]["model"], server.cfg()["models"]["vision"])
        c3 = make("img3", [("only.png", PNG)], "Only Image")
        j = waitjob(call("/api/concepts/extract", {"rev_dir": c3["rev_dir"]})[1]["job"]); self.assertEqual(j["result"]["input"], "1 image(s)")
        # nothing to read: clear message, not the old image-only error
        d = server.new_revision_dir("CS-EMPTY")[0]; (d / "concept.json").write_text(json.dumps({"id": "CS-EMPTY", "revision": 1, "name": "x", "category": "prop"}))
        j = waitjob(call("/api/concepts/extract", {"rev_dir": str(d)})[1]["job"]); self.assertEqual(j["status"], "error"); self.assertIn("nothing to read yet", j["error"]); self.assertNotIn("no model-readable image", j["error"])

    def test_2_category_first_method_and_unsupported(self):
        a = make("m1", [("a.txt", b"A coolant pump, interactive machinery with a valve.")], "Pump")
        b = make("m2", [("b.txt", b"A hostile creature that transforms into a second form when damaged.")], "Shifter")
        n = make("m3", [("n.txt", b"A big wall panel.")], "")
        cs = {c["id"]: c for c in call("/api/concepts")[1]}
        self.assertEqual(cs[a["id"]]["method_detail"]["class"], "interactive_machinery")
        self.assertFalse(cs[b["id"]]["method_detail"]["supported"]); self.assertIn("UNSUPPORTED", cs[b["id"]]["proposed_method"])
        self.assertTrue(any("no category" in x.lower() for x in cs[n["id"]]["method_detail"]["notes"]))
        st, r = call("/api/jobs/from_concept", {"rev_dir": b["rev_dir"]}); self.assertEqual(st, 400); self.assertIn("NOT SUPPORTED", r["error"])
        plan = server.concept_job_plan(__import__("concepts").load_concept(a["rev_dir"])); self.assertEqual((plan["workflow"], plan["rig_template"]), ("prop", None))

    def test_3_lifecycle_filters_bulk_trash_restore(self):
        a = make("l1", [("a.txt", b"A creature.")], "Practice A"); b = make("l2", [("b.txt", b"A crate.")], "Practice B"); c = make("l3", [("c.txt", b"A prop.")], "Practice C")
        for x in (a, b, c): self.assertEqual(call("/api/assets/action", {"action": "favorite" if x is a else "archive" if x is b else "protect", "items": [x["rev_dir"]]})[0], 200)
        cs = {x["id"]: x for x in call("/api/concepts")[1]}
        self.assertTrue(cs[a["id"]]["lifecycle"]["favorite"]); self.assertEqual(cs[b["id"]]["lifecycle"]["state"], "archived"); self.assertTrue(cs[c["id"]]["lifecycle"]["protected"]); self.assertEqual(cs[a["id"]]["lifecycle"]["kind"], "practice")
        call("/api/assets/action", {"action": "restore_archive", "items": [b["rev_dir"]]}); self.assertNotEqual({x["id"]: x for x in call("/api/concepts")[1]}[b["id"]]["lifecycle"]["state"], "archived")
        # preview does not change anything; protected item is blocked
        st, pv = call("/api/assets/action", {"action": "trash", "items": [a["rev_dir"], c["rev_dir"]]}); self.assertTrue(pv["preview"]); self.assertEqual((pv["allowed"], pv["blocked"]), (1, 1))
        self.assertTrue(pathlib.Path(a["rev_dir"]).exists())
        st, r = call("/api/assets/action", {"action": "trash", "items": [a["rev_dir"], c["rev_dir"]], "confirm": True}); self.assertEqual((r["moved"], r["blocked"]), (1, 1))
        self.assertFalse(pathlib.Path(a["rev_dir"]).exists()); self.assertTrue(pathlib.Path(c["rev_dir"]).exists())
        tr = call("/api/trash")[1]; self.assertTrue(any(t["concept_id"] == a["id"] for t in tr)); self.assertTrue(call("/api/knowledge")[1])
        call("/api/trash/restore", {"concept_id": a["id"]}); self.assertTrue(pathlib.Path(a["rev_dir"]).exists())
        # empty trash needs the exact phrase
        call("/api/assets/action", {"action": "trash", "items": [b["rev_dir"]], "confirm": True})
        self.assertEqual(call("/api/trash/empty", {"confirm": "yes"})[0], 400); self.assertTrue(call("/api/trash")[1])
        st, e = call("/api/trash/empty", {"confirm": "EMPTY TRASH"}); self.assertEqual(st, 200); self.assertGreaterEqual(e["deleted_items"], 1); self.assertFalse(call("/api/trash")[1])

    def test_4_dependency_protection_active_job(self):
        x = make("d1", [("a.txt", b"A prop.")], "Dep"); d = server.db()
        tid = d.add(x["rev_dir"], x["id"], 1, "h"); d.set(tid, "running")
        st, pv = call("/api/assets/action", {"action": "trash", "items": [x["rev_dir"]]}); self.assertEqual(pv["allowed"], 0); self.assertIn("Active production job", " ".join(pv["items"][0]["blockers"]))
        st, r = call("/api/assets/action", {"action": "trash", "items": [x["rev_dir"]], "confirm": True}); self.assertEqual(r["moved"], 0); self.assertTrue(pathlib.Path(x["rev_dir"]).exists())

    def test_5_storage_retention_cleanup_lowdisk(self):
        st, s = call("/api/storage"); self.assertEqual(st, 200); self.assertIn("ai_models", s["categories"]); self.assertGreater(s["disk_free"], 0); self.assertTrue(s["assets"])
        st, r = call("/api/retention", {"allow_permanent_delete": False, "policies": {"practice_assets": {"enabled": True, "days": 0}}}); self.assertEqual(r["policies"]["practice_assets"]["days"], 0)
        st, pv = call("/api/cleanup/preview"); self.assertEqual(st, 200); self.assertTrue(any(i["policy"] == "practice_assets" for i in pv["items"]))
        self.assertEqual(call("/api/cleanup/run", {})[0], 400)
        st, run = call("/api/cleanup/run", {"confirm": True}); self.assertEqual(st, 200); self.assertFalse(run["purged"]["deleted_items"]); self.assertTrue(call("/api/trash")[1])
        call("/api/retention", {"low_disk_block_gb": 10 ** 9})
        st, r = call("/api/jobs/submit_brief", {"brief": "A small wooden crate prop for testing"}); self.assertEqual(st, 400); self.assertIn("paused", r["error"])
        self.assertFalse(server.worker_action("start")[0])
        call("/api/retention", {"low_disk_block_gb": 0, "low_disk_warn_gb": 0})


if __name__ == "__main__": unittest.main(verbosity=2)
