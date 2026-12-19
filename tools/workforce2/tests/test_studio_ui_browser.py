"""BROWSER test of the Asset Studio UI responsiveness layer (Linux sandbox, headless Chrome via Playwright, real Studio server + real task DB).
NOT a Windows/hardware test and not a test of the worker: the worker's answers are stubbed where a test needs a slow, failing or absent reply.
    python tests/test_studio_ui_browser.py
Covers: instant pressed state, busy spinner, duplicate-submit guard (rapid clicks), success / failure / unreachable notifications, button recovery,
disabled-state reasons, live progress panel from real status.json + task history + attempts index, indeterminate vs measured percentage, cancel API."""
import sys, os, json, time, tempfile, pathlib, threading, unittest

HERE = pathlib.Path(__file__).resolve().parent; WF = HERE.parent
TMP = pathlib.Path(tempfile.mkdtemp()); PORT = 18766
cfg = json.load(open(WF / "config.json"))
cfg.update(workspace=str(TMP / "prod"), concepts_root=str(TMP / "prod/Concepts"), library_root=str(TMP / "nolib"), max_hours=1)
(TMP / "prod").mkdir(); json.dump(cfg, open(TMP / "config.json", "w"))
os.environ["STUDIO_CONFIG"] = str(TMP / "config.json"); os.environ["STUDIO_PORT"] = str(PORT)
sys.path.insert(0, str(WF / "studio")); sys.path.insert(0, str(WF / "app"))
import server  # noqa

srv = server.ThreadingHTTPServer(("127.0.0.1", PORT), server.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d/" % PORT
CHROME = next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.exists(p)), None)

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None


def seed_running_task():
    """Real DB rows + real control files, so /api/progress is exercised against what the worker actually writes."""
    ws = pathlib.Path(cfg["workspace"]); (ws / "control").mkdir(parents=True, exist_ok=True); (ws / "logs").mkdir(exist_ok=True)
    d = server.db(); tid = d.add("rev", "CS-9999", 1, "hash9999"); d.set(tid, "running", attempts=1)
    run = ws / "output" / "CS-9999" / "run-1"; run.mkdir(parents=True)
    atts = [{"attempt": 1, "reference": "crop_01.png", "seed": 56, "status": "validated", "score": 5, "dims_rel_err": 0.12, "tris": 50000, "gen_seconds": 71.0},
            {"attempt": 2, "reference": "crop_02.png", "seed": 73, "status": "generating"}]
    (run / "attempts_index.json").write_text(json.dumps({"attempts": atts, "budget": {"attempts": 12}}))
    for st in ("unloading language models", "preparing reference", "ComfyUI: Sampler", "Blender refinement", "ComfyUI: Sampler"):
        d.hist(tid, "stage", st); time.sleep(0.02)
    status = {"pid": os.getpid(), "started": time.time() - 300, "task_id": tid, "concept_id": "CS-9999", "stage": "ComfyUI: Sampler", "since": time.time() - 20, "view_mode": "background",
              "engine": "comfyui", "attempt": 2, "max_attempts": 12, "profile": "quality", "reference": "crop_02.png", "seed": 73, "best": 1, "progress": 0.42, "run_dir": str(run)}
    (ws / "control" / "status.json").write_text(json.dumps(status)); (ws / "control" / "worker.pid").write_text(str(os.getpid()))
    (ws / "logs" / "worker.log").write_text("2026-12-18 11:00:00 task 1 started\n2026-12-18 11:01:00 WARN: generation try 1 failed: timeout\n2026-12-18 11:01:30 RES gpu=60\n")
    return tid


@unittest.skipUnless(sync_playwright and CHROME, "needs playwright and a Chrome/Chromium binary")
class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start(); cls.br = cls.pw.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        cls.tid = seed_running_task()

    @classmethod
    def tearDownClass(cls):
        cls.br.close(); cls.pw.stop()

    def page(self, tab=None):
        pg = self.br.new_page(viewport={"width": 1300, "height": 900}); self.errors = []
        pg.on("pageerror", lambda e: self.errors.append(str(e))); pg.goto(URL); pg.wait_for_selector("#bStart")
        if tab: pg.click("text=" + tab)
        return pg

    def test_1_rapid_clicks_send_one_request_and_show_busy_then_done(self):
        pg = self.page('Monitor'); calls = []
        orig = server.worker_action
        import threading
        gate = threading.Event()
        def slow(action):
            calls.append(action); gate.wait(15); return True, "started"      # held open until the test has observed the busy state (no sleeps/races)
        server.worker_action = slow
        try:
            btn = pg.locator('button:has-text("Stop workforce Ollama")')   # locator.click waits until the button is attached, visible and STABLE (the Monitor tab re-renders while it loads; fixed coordinates missed it)
            t0 = time.time(); btn.click()
            pg.wait_for_function("document.querySelector('#ack').textContent.startsWith('\u2026 ')", timeout=4000)
            first_feedback_s = time.time() - t0
            self.assertTrue(pg.evaluate("[...document.querySelectorAll('button')].some(b=>b.classList.contains('busy'))"), "busy spinner while the request is pending")
            for _ in range(5): btn.click(force=True, timeout=3000, no_wait_after=True)                      # five more real rapid clicks while the first request is still pending
            gate.set()
            pg.wait_for_function("document.querySelector('#ack').textContent.startsWith('Succeeded')", timeout=8000)
            self.assertEqual(len(calls), 1, "duplicate submissions must be suppressed: %s" % calls)
            self.assertLess(first_feedback_s, 1.0, "acknowledgement must be near-instant")
            self.assertFalse(pg.evaluate("[...document.querySelectorAll('button')].some(b=>b.classList.contains('busy'))"), "busy state must clear")
            self.assertEqual(self.errors, [])
        finally:
            server.worker_action = orig

    def test_2_failure_is_reported_and_button_recovers(self):
        pg = self.page("Monitor"); B = 'button:has-text("Stop workforce Ollama")'
        pg.route("**/api/worker", lambda r: r.fulfill(status=500, content_type="application/json", body=json.dumps({"error": "boom"})))
        pg.click(B)
        pg.wait_for_function("document.querySelector('#ack').textContent.startsWith('Failed')", timeout=4000)
        self.assertIn("boom", pg.inner_text("#ack")); self.assertIn("err", pg.get_attribute("#ack", "class"))
        self.assertFalse(pg.evaluate("document.querySelector('%s')?.classList.contains('busy')" % "#mon + button" ) or False)
        pg.unroute("**/api/worker"); calls = []
        pg.route("**/api/worker", lambda r: (calls.append(1), r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "detail": "again", "worker": {"state": "stopped", "pid": None, "status": {}}}))))
        pg.click(B); pg.wait_for_function("document.querySelector('#ack').textContent.startsWith('Succeeded')", timeout=4000)
        self.assertEqual(len(calls), 1, "a failed action can be retried")

    def test_3_unreachable_server_is_explained(self):
        pg = self.page("Monitor"); pg.route("**/api/worker", lambda r: r.abort())
        pg.click('button:has-text("Stop workforce Ollama")')
        pg.wait_for_function("document.querySelector('#ack').textContent.includes('cannot reach')", timeout=4000)

    def test_4_disabled_buttons_explain_themselves(self):
        pg = self.page(); pg.wait_for_function("document.querySelector('#bPause').title.length>0 || document.querySelector('#bStart').title.length>0", timeout=5000)
        titles = pg.evaluate("[...document.querySelectorAll('#bStart,#bPause,#bResume,#bStop,#bEmerg')].filter(b=>b.disabled).map(b=>b.title)")
        self.assertTrue(titles and all(titles), "every disabled worker button has a reason: %s" % titles)

    def test_5_progress_panel_from_real_status_and_history(self):
        p = server.progress_view()
        self.assertEqual(p["task_id"], self.tid); self.assertEqual(p["attempt"], 2); self.assertEqual(p["percent"], 42)
        self.assertTrue(p["stages_done"], "completed stages from task history"); self.assertEqual(len(p["attempts"]), 2)
        self.assertTrue(any("WARN" in w for w in p["warnings"])); self.assertFalse(any(" RES " in l for l in p["log"]))
        self.assertTrue(p["cancelable"])
        pg = self.page(); pg.click("text=3 Production"); pg.wait_for_function("document.querySelector('#prog').innerText.includes('CS-9999')", timeout=8000)
        txt = pg.inner_text("#prog"); self.assertIn("attempt 2 of 12", txt); self.assertIn("42%", txt); self.assertIn("Cancel this task", txt); self.assertIn("completed steps", txt.lower())
        self.assertTrue(pg.is_visible("#nowbar")); self.assertEqual(self.errors, [])
        pg.screenshot(path=str(TMP / "progress.png"))

    def test_6_indeterminate_when_not_measurable(self):
        ws = pathlib.Path(cfg["workspace"]); st = json.loads((ws / "control" / "status.json").read_text()); st.pop("progress"); st["stage"] = "Blender refinement"
        (ws / "control" / "status.json").write_text(json.dumps(st))
        p = server.progress_view(); self.assertIsNone(p["percent"]); self.assertEqual(p["attempts_total"], 12)
        pg = self.page(); pg.click("text=3 Production"); pg.wait_for_function("document.querySelector('#prog').innerText.includes('no measurable percentage')", timeout=8000)
        self.assertGreaterEqual(pg.locator("#prog .pfill.indet").count(), 1)

    def test_7_cancel_marks_only_the_running_task(self):
        ok, m = server.cancel_task(self.tid + 99); self.assertFalse(ok)
        ok, m = server.cancel_task(self.tid); self.assertTrue(ok, m)
        self.assertEqual((pathlib.Path(cfg["workspace"]) / "control" / "CANCEL").read_text(), str(self.tid))
        pg = self.page(); pg.route("**/api/progress/cancel", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "detail": "cancel requested"})))
        pg.click("text=3 Production"); pg.wait_for_selector("text=Cancel this task"); pg.once("dialog", lambda d: d.accept()); pg.click("text=Cancel this task")
        pg.wait_for_function("document.querySelector('#ack').textContent.includes('Cancel this task')", timeout=4000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
