"""SOFTWARE test (Linux sandbox, bpy wheel, FAKE LLM). Not a hardware/Ollama test. Exercises queue, gates, generators, validation, repair, recovery."""
import sys, os, json, tempfile, pathlib, shutil, stat, unittest
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "app")); sys.path.insert(0, str(HERE.parent / "blender"))
import worker, concepts, wfdb

GOOD = {"base_w": 0.8, "base_l": 1.6, "base_h": 0.1, "housing_radius": 0.3, "housing_length": 0.5, "motor_radius": 0.25, "motor_length": 0.6, "pipe_radius": 0.08,
        "pipe_length": 0.5, "flange_scale": 1.6, "flange_thickness": 0.03, "ribs": 5, "wear": 0.4, "color_a": [0.5, 0.52, 0.55], "color_b": [0.1, 0.3, 0.6], "seed": 7}

class FakeLLM:
    def __init__(self, script): self.script = list(script); self.calls = []
    def chat_json(self, model, messages, schema, images=None, tries=2, temperature=0.2):
        self.calls.append(messages[-1]["content"][:60])
        if "reason" in schema.get("required", []):  # family-decision call: peek, do not consume
            n = self.script[0]; return {"family": n["family"], "needs_higher_level": n.get("needs_higher_level", False), "reason": n.get("reason_unsupported", "")}
        return self.script.pop(0)

def spec(params, family="machinery", **kw):
    d = {"family": family, "params": params, "mandatory_features": ["flanged pipes"], "ambiguities": [], "conflicts": [], "needs_higher_level": False}; d.update(kw); return d

def mk_concept(root, cid, rev, **extra):
    d = pathlib.Path(root) / cid / ("revision-%03d" % rev); d.mkdir(parents=True)
    c = {"id": cid, "revision": rev, "name": "Test " + cid, "category": "machinery", "dimensions_m": {"x": 1.195, "y": 1.6, "z": 1.195}}; c.update(extra)
    json.dump(c, open(d / "concept.json", "w")); (d / "description.md").write_text("A coolant pump on a base plate with flanged pipes.")
    return d

class T(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(); shim = pathlib.Path(self.ws) / "blender_shim.sh"
        shim.write_text('#!/bin/sh\nshift 4\nexec python3 "$1" "${@:2}"\n'.replace('"${@:2}"', '"$@"'))
        # args: --background --factory-startup --python SCRIPT -- a b  -> shift 4 leaves: -- a b ... fix below
        shim.write_text('#!/bin/sh\nSCRIPT="$4"; shift 4\nexec python3 "$SCRIPT" "$@"\n'); shim.chmod(0o755)
        self.cfg = json.load(open(HERE.parent / "config.json"))
        self.cfg.update(workspace=self.ws + "/prod", concepts_root=self.ws + "/prod/Concepts", blender_exe=str(shim), max_hours=1, blender_timeout_s=200,
                        limits={"gpu_temp_pause_c": 999, "min_free_ram_mb": 1, "min_free_disk_gb": 0})
        os.makedirs(self.cfg["concepts_root"])
    def W(self, script): return worker.Worker(self.cfg, llm=FakeLLM(script), log=lambda m: print("  LOG", m))

    def test_unauthorized_and_outdated_rejected_and_test_asset_with_repair(self):
        cr = self.cfg["concepts_root"]
        mk_concept(cr, "ENT-UNAPPROVED", 1)                       # no approval, not disposable
        d = mk_concept(cr, "ENT-OUTDATED", 1)
        json.dump({"approved_for_production": True, "approved_by": "owner", "concept_id": "ENT-OUTDATED", "revision": 1, "content_hash": concepts.content_hash(d)}, open(d / "approval.json", "w"))
        (d / "description.md").write_text("EDITED after approval")  # makes approval outdated
        mk_concept(cr, "TEST-PUMP", 1, disposable_test=True)
        bad = dict(GOOD, housing_radius=5.0)                      # out of range -> spec repair
        wrong = dict(GOOD, base_h=0.3)                            # valid but wrong height -> dimension repair
        w = self.W([spec(bad), spec(wrong), spec(GOOD)])
        w.run(once=True)
        rows = {r["concept_id"]: r for r in w.db.all()}
        self.assertEqual(rows["ENT-UNAPPROVED"]["state"], "blocked"); self.assertIn("preliminary", rows["ENT-UNAPPROVED"]["error"])
        self.assertEqual(rows["ENT-OUTDATED"]["state"], "blocked"); self.assertIn("outdated", rows["ENT-OUTDATED"]["error"])
        t = rows["TEST-PUMP"]; self.assertEqual(t["state"], "awaiting_review", t["error"]); self.assertGreaterEqual(t["repair_attempts"], 1)
        rec = json.load(open(pathlib.Path(self.ws) / "prod/awaiting_review/TEST-PUMP_r001/asset_record.json"))
        self.assertTrue(rec["validation"]["ok"]); self.assertEqual(rec["seed"], 7)
        self.assertTrue((pathlib.Path(self.ws) / "prod/supervisor/latest/summary.md").exists())

    def test_real_approval_then_revision_invalidates(self):
        cr = self.cfg["concepts_root"]; d = mk_concept(cr, "ENT-A", 1)
        json.dump({"approved_for_production": True, "approved_by": "owner", "concept_id": "ENT-A", "revision": 1, "content_hash": concepts.content_hash(d)}, open(d / "approval.json", "w"))
        self.assertTrue(concepts.check_eligibility(d)[0])
        d2 = mk_concept(cr, "ENT-A", 2)   # new revision has no approval
        self.assertFalse(concepts.check_eligibility(d2)[0])
        self.assertEqual(concepts.discover(cr), [str(d2)])  # only newest revision runs

    def test_unsupported_blocked_and_restart_recovery(self):
        cr = self.cfg["concepts_root"]; mk_concept(cr, "TEST-CREATURE", 1, disposable_test=True, category="creature")
        w = self.W([spec({}, family="unsupported", needs_higher_level=True, reason_unsupported="organic creature")]); w.run(once=True)
        t = w.db.all()[0]; self.assertEqual(t["state"], "blocked"); self.assertIn("beyond current worker capabilities", t["error"])
        # restart recovery: simulate crash mid-run
        w.db.c.execute("INSERT INTO tasks(rev_dir,concept_id,revision,content_hash,state,created,updated) VALUES('x','X',1,'h','running',0,0)"); w.db.c.commit()
        w2 = self.W([]); self.assertEqual(w2.db.recover(), 1)
        self.assertEqual([r for r in w2.db.all() if r["concept_id"] == "X"][0]["state"], "pending")

    def test_failed_job_bounded_and_skipped(self):
        cr = self.cfg["concepts_root"]; mk_concept(cr, "TEST-BAD", 1, disposable_test=True, dimensions_m={"x": 9.0, "y": 9.0, "z": 9.0}); mk_concept(cr, "TEST-OK", 1, disposable_test=True)
        wrong = dict(GOOD, base_h=0.3)
        # TEST-BAD: always wrong dims (4 attempts incl. 3 repairs all return wrong); then TEST-OK succeeds
        w = self.W([spec(wrong)] * 7 + [spec(GOOD)]); w.run(once=True)
        rows = {r["concept_id"]: r for r in w.db.all()}
        self.assertEqual(rows["TEST-BAD"]["state"], "failed"); self.assertEqual(rows["TEST-OK"]["state"], "awaiting_review")

    def test_equipment_route_fresh_submission(self):
        """a fresh written request routes through the worker to the deterministic equipment generator (no LLM call, no creature rigging) and lands in awaiting_review."""
        cr = self.cfg["concepts_root"]
        for cid, cat, desc in (("EQ-WRENCH", "tool", "Create a functional 24 mm repair wrench."), ("EQ-VALVE", "mechanical", "A DN100 industrial valve with a rotating handle.")):
            d = mk_concept(cr, cid, 1, category=cat, disposable_test=True, dimensions_m=None); (d / "description.md").write_text(desc)
        w = self.W([]); w.run(once=True)
        rows = {r["concept_id"]: r for r in w.db.all()}
        for cid in ("EQ-WRENCH", "EQ-VALVE"):
            self.assertEqual(rows[cid]["state"], "awaiting_review", rows[cid]["error"])
            rec = json.load(open(pathlib.Path(rows[cid]["result"]["dir"] if isinstance(rows[cid]["result"], dict) else json.loads(rows[cid]["result"])["dir"]) / "asset_record.json"))
            self.assertTrue(rec["candidates"][0]["valid"]); self.assertFalse(rec["maturity"]["production_ready"]); self.assertIn("creature rigging bypassed", rec["rigging"])


class TF(unittest.TestCase):
    def test_autofit_hits_target(self):
        import gen
        bad = dict(GOOD, base_h=0.3, pipe_length=1.0)
        q, pd, ch = gen.fit_params("machinery", gen.validate_params("machinery", bad)[0], [1.2, 1.6, 1.2])
        for i, e in enumerate([1.2, 1.6, 1.2]): self.assertLess(abs(pd[i] - e) / e, 0.03)
if __name__ == "__main__":
    unittest.main(verbosity=2)
