"""Safety rules of the local developer, enforced by software (sandbox, no model): allow-list, exact-once search, syntax check, tests restored
from the trusted install, base must fail acceptance, nothing pushed, local-only HTTP client."""
import json, pathlib, shutil, subprocess, sys, tempfile, unittest
HERE = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(HERE)); import devloop

TASK = {"id": "TX", "allowed_files": ["pkg/mod.py"], "acceptance": ["tools/devstudio/tasks/T001/test_T001.py"]}


class T(unittest.TestCase):
    def setUp(self):
        self.wt = pathlib.Path(tempfile.mkdtemp()); (self.wt / "pkg").mkdir(); (self.wt / "pkg" / "mod.py").write_text("A = 1\nB = 1\n")
        (self.wt / "other.py").write_text("SECRET = 1\n")

    def ap(self, edits): return devloop.apply_edits(self.wt, TASK, edits)

    def test_path_outside_allow_list_rejected(self):
        ok, why = self.ap([{"path": "other.py", "search": "SECRET = 1", "replace": "SECRET = 2"}]); self.assertFalse(ok); self.assertIn("not in the allowed", why)
        ok, _ = self.ap([{"path": "../pkg/mod.py", "search": "A = 1", "replace": "A = 2"}]); self.assertFalse(ok)
        self.assertEqual((self.wt / "other.py").read_text(), "SECRET = 1\n")

    def test_search_must_match_exactly_once(self):
        ok, why = self.ap([{"path": "pkg/mod.py", "search": "= 1", "replace": "= 2"}]); self.assertFalse(ok); self.assertIn("2 times", why)
        ok, why = self.ap([{"path": "pkg/mod.py", "search": "C = 1", "replace": "C = 2"}]); self.assertFalse(ok); self.assertIn("0 times", why)

    def test_invalid_python_rejected_and_not_written(self):
        ok, why = self.ap([{"path": "pkg/mod.py", "search": "A = 1", "replace": "A = ("}]); self.assertFalse(ok); self.assertIn("invalid Python", why)
        self.assertEqual((self.wt / "pkg" / "mod.py").read_text(), "A = 1\nB = 1\n")

    def test_valid_edit_applied(self):
        ok, _ = self.ap([{"path": "pkg/mod.py", "search": "A = 1", "replace": "A = 2"}]); self.assertTrue(ok); self.assertIn("A = 2", (self.wt / "pkg" / "mod.py").read_text())

    def test_tampered_acceptance_test_is_restored(self):
        f = self.wt / TASK["acceptance"][0]; f.parent.mkdir(parents=True); f.write_text("def test_ok(): pass\n")
        devloop.restore_trusted(TASK, self.wt); self.assertIn("ResourceWarning", f.read_text())

    def test_no_push_or_merge_in_code(self):
        src = (HERE / "devloop.py").read_text()
        for bad in ('"push"', "'push'", '"merge"', "'merge'", "--force"): self.assertNotIn(bad, src)

    def test_http_client_ignores_proxies(self):
        op = devloop.local_opener(); self.assertFalse(any(isinstance(h, __import__("urllib.request").request.ProxyHandler) and h.proxies for h in op.handlers))


if __name__ == "__main__": unittest.main()


class K(unittest.TestCase):
    def test_retrieval_finds_recipe_and_is_bounded(self):
        import knowledge; db = pathlib.Path(tempfile.mkdtemp()) / "k.db"; knowledge.build(HERE.parents[1], db)
        r = knowledge.query(db, "AO darker on lower LODs bake", k=4, budget=3000)
        self.assertTrue(r and r[0]["path"].endswith("R-0002-source-ao-transfer.md"), [x["path"] for x in r]); self.assertLessEqual(sum(len(x["text"]) for x in r), 3000)


class P(unittest.TestCase):
    def test_parse_response_diagnoses_empty_and_thinking(self):
        with self.assertRaises(devloop.ModelOutputError) as c:
            devloop.parse_response({"message": {"content": "", "thinking": "x" * 500}, "done_reason": "length", "eval_count": 9000}, 400.0)
        self.assertEqual(c.exception.stats["done_reason"], "length"); self.assertEqual(c.exception.stats["thinking_chars"], 500)
        with self.assertRaises(devloop.ModelOutputError): devloop.parse_response({"message": {"content": "not json"}}, 1.0)
        out, st = devloop.parse_response({"message": {"content": '{"analysis": "a", "edits": []}'}, "eval_count": 10, "eval_duration": 1e9}, 1.0)
        self.assertEqual(out["analysis"], "a"); self.assertEqual(st["tok_per_s"], 10.0)
