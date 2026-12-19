import sys, pathlib, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "providers"))
import semantic

def chain(B, names, parent, start, step):
    p = parent; x, y, z = start
    for n in names:
        B[n] = {"parent": p, "head": (x, y, z), "tail": (x + step[0], y + step[1], z + step[2])}; p = n; x += step[0]; y += step[1]; z += step[2]
    return p

def humanoid(scramble=False):
    B = {"r": {"parent": None, "head": (0, 0, 1.0), "tail": (0, 0, 1.1)}}
    s1 = chain(B, ["s1", "s2", "s3"], "r", (0, 0, 1.1), (0, 0, .12))          # spine up to the shoulder bone s3
    chain(B, ["n", "h"], "s3", (0, 0, 1.46), (0, 0, .12))                      # neck, head
    for sgn, t in ((1, "a"), (-1, "b")): chain(B, [t + "1", t + "2", t + "3", t + "4"], "s3", (sgn * .05, 0, 1.45), (sgn * .2, 0, 0))
    for sgn, t in ((1, "c"), (-1, "d")): chain(B, [t + "1", t + "2", t + "3", t + "4"], "r", (sgn * .1, 0, .95), (0, .05, -.25))
    return B

class T(unittest.TestCase):
    def test_humanoid(self):
        r = semantic.identify(humanoid()); n = r["names"]
        self.assertGreaterEqual(r["confidence"], 0.9); self.assertIsNotNone(r["unity_humanoid"])
        self.assertEqual((n["r"], n["n"], n["h"], n["a2"], n["b2"], n["c1"], n["d3"]), ("pelvis", "neck", "head", "upperarm.L", "upperarm.R", "thigh.L", "foot.R"))
        self.assertEqual(len(set(n.values())), len(n))                         # names unique
    def test_always_warns_left_right(self):
        self.assertTrue(any("verify_left_right" in x for x in semantic.identify(humanoid())["notes"]))
    def test_quadruped_is_not_humanoid(self):
        B = {"r": {"parent": None, "head": (0, 0, .8), "tail": (0, .1, .8)}}   # horizontal spine
        chain(B, ["s1", "s2", "s3"], "r", (0, .1, .8), (0, .3, 0))
        chain(B, ["n", "h"], "s3", (0, 1.0, .85), (0, .2, .1))
        for sgn, t in ((1, "a"), (-1, "b")): chain(B, [t + "1", t + "2", t + "3", t + "4"], "s3", (sgn * .1, 1.0, .8), (0, 0, -.2))
        for sgn, t in ((1, "c"), (-1, "d")): chain(B, [t + "1", t + "2", t + "3", t + "4"], "r", (sgn * .1, 0, .8), (0, 0, -.2))
        r = semantic.identify(B); self.assertIsNone(r["unity_humanoid"])
    def test_garbage_gets_low_confidence(self):
        B = {"r": {"parent": None, "head": (0, 0, 0), "tail": (0, 0, 1)}, "x": {"parent": "r", "head": (0, 0, 1), "tail": (0, 0, 2)}}
        r = semantic.identify(B); self.assertLess(r["confidence"], 0.6); self.assertIsNone(r["unity_humanoid"])
if __name__ == "__main__": unittest.main()
