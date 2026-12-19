"""Studio unified pipeline: written equipment / environment requests are routed, generated, registered and gated (SANDBOX, Blender via shim; not the installed app)."""
import json, os, pathlib, sys, tempfile, unittest
H = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(H / "app")); sys.path.insert(0, str(H))
import pipeline
class T(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(); shim = pathlib.Path(self.ws) / "bl.sh"; shim.write_text('#!/bin/sh\nSCRIPT="$4"; shift 4\nexec python3 "$SCRIPT" "$@"\n'); shim.chmod(0o755)
        self.cfg = json.load(open(H / "config.json")); self.cfg.update(workspace=self.ws + "/prod", blender_exe=str(shim), blender_timeout_s=300); os.makedirs(self.cfg["workspace"])
    def run_job(self, brief, **ov):
        d = pipeline.submit(self.cfg["workspace"], brief, overrides=ov); return pipeline.run(d, self.cfg)
    def test_flashlight_end_to_end(self):
        j = self.run_job("Create a rugged industrial flashlight with a rechargeable battery.", asset_id="T-FLASH")
        self.assertEqual(j.j["interpretation"]["workflow"], "equipment"); self.assertEqual(j.j["state"], "completed"); self.assertTrue(j.j["verdict"]["technical_qa_passed"])
        rec = json.load(open(pathlib.Path(self.cfg["workspace"]) / "awaiting_review" / "T-FLASH_r001" / "asset_record.json")); self.assertFalse(rec["maturity"]["production_ready"]); self.assertTrue(rec["candidates"][0]["valid"])
        self.assertTrue(any("NOT validated in Unity" in n for n in j.j["verdict"]["notes"]))
    def test_failed_generation_is_not_registered_or_approved(self):
        j = self.run_job("Create a functional repair wrench.", asset_id="T-BAD", params={"length": 9.0})
        self.assertEqual(j.j["state"], "failed"); self.assertFalse(j.j["verdict"]["technical_qa_passed"]); self.assertFalse((pathlib.Path(self.cfg["workspace"]) / "awaiting_review" / "T-BAD_r001").exists())
    def test_station_job(self):
        j = self.run_job("Create a multi-level coolant pumping station.", asset_id="T-ST", seed=3); self.assertEqual(j.j["interpretation"]["workflow"], "station"); self.assertEqual(j.j["state"], "completed")
    def test_creatures_not_hijacked(self):
        self.assertEqual(pipeline.interpret_brief("a humanoid creature holding a wrench")["workflow"], "character")
if __name__ == "__main__": unittest.main()
