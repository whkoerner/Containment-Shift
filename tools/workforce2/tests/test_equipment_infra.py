import json, os, subprocess, sys, tempfile, unittest, pathlib
H = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(H))
import infra
sys.path.insert(0, str(H / "blender")); import station
class T(unittest.TestCase):
    def test_station_layout_valid_and_deterministic(self):
        a, b = station.layout(1), station.layout(1); self.assertEqual(a, b); self.assertTrue(station.validate_layout(a)["pass"])
    def test_station_rejects_bad_stairs(self):
        L = station.layout(1); L["stairs"][0]["steps"] = 5; self.assertFalse(station.validate_layout(L)["pass"])
    def test_station_alt_route_required(self):
        L = station.layout(1); L["decks"] = [d for d in L["decks"] if d["id"] != "catwalk"]; self.assertFalse(station.validate_layout(L)["pass"])
    def test_mating_and_mismatch(self):
        def man(dn, n): return {"family": "x", "tag": n, "sockets": [{"name": "a", "dn": dn, "pn": 16, "bolts": 8, "bolt_circle_m": .18, "position_m": [0, 0, 0], "direction": [0, 0, -1]}, {"name": "b", "dn": dn, "pn": 16, "bolts": 8, "bolt_circle_m": .18, "position_m": [0, 0, 1], "direction": [0, 0, 1]}]}
        A = infra.Assembly(); A.add_root("p", man(100, "p")); A.connect("p", "b", "q", man(100, "q"), "a"); A.connect("q", "b", "r", man(100, "r"), "b")
        self.assertTrue(A.validate()["pass"])
        with self.assertRaises(ValueError): A.connect("r", "a", "z", man(150, "z"), "a")
    def test_queue_runner_failfast_on_bad_spec(self):
        d = tempfile.mkdtemp(); q = os.path.join(d, "q.json"); json.dump([{"id": "bad", "family": "wrench", "params": {"length": 9.0}}], open(q, "w"))
        r = subprocess.run([sys.executable, str(H / "equipment_queue.py"), q, os.path.join(d, "o")], capture_output=True, text=True); self.assertEqual(r.returncode, 1)
if __name__ == "__main__": unittest.main()
