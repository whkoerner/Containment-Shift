"""Sandbox tests for the ComfyUI adapter against a FAKE local server (software test only, NOT a hardware test)."""
import sys, json, threading, http.server, socketserver, pathlib, tempfile, unittest, base64, hashlib, struct, time, shutil, os, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
import comfy

STATE = {"prompts": {}, "freed": 0, "interrupted": [], "uploads": [], "ws_events": []}

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _j(self, o, code=200):
        b = json.dumps(o).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith("/ws") and self.headers.get("Upgrade", "").lower() == "websocket":
            key = self.headers["Sec-WebSocket-Key"]; acc = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
            self.send_response(101); self.send_header("Upgrade", "websocket"); self.send_header("Connection", "Upgrade"); self.send_header("Sec-WebSocket-Accept", acc); self.end_headers()
            for m in ({"type": "executing", "data": {"node": "3"}}, {"type": "progress", "data": {"value": 4, "max": 12, "node": "3"}}):
                p = json.dumps(m).encode(); self.wfile.write(bytes([0x81, len(p)]) + p); self.wfile.flush()
            time.sleep(1.5); return
        if self.path == "/system_stats": return self._j({"system": {"comfyui_version": "fake"}, "devices": []})
        if self.path == "/queue": return self._j({"queue_running": [[0, pid] for pid, p in STATE["prompts"].items() if p["state"] == "run"], "queue_pending": []})
        m = re.match(r"/history/(.+)", self.path)
        if m:
            p = STATE["prompts"].get(m.group(1))
            if not p or p["state"] != "done": return self._j({})
            return self._j({m.group(1): {"status": {"status_str": "success", "completed": True, "messages": []}, "outputs": {"322": {"3d": [{"filename": "x.glb", "subfolder": "bench", "type": "output"}]}}}})
        if self.path.startswith("/view"):
            b = b"glTF-fake-bytes"; self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        self._j({}, 404)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n)
        if self.path == "/upload/image": STATE["uploads"].append(len(body)); return self._j({"name": "up.png", "subfolder": "", "type": "input"})
        if self.path == "/prompt":
            d = json.loads(body); 
            if d["prompt"]["122"]["inputs"]["image"] == "bad": return self._j({"error": "x", "node_errors": {}}, 400)
            pid = "p%d" % (len(STATE["prompts"]) + 1); STATE["prompts"][pid] = {"state": "run", "wf": d["prompt"]}
            threading.Timer(1.0 if not STATE.get("slow") else 30, lambda: STATE["prompts"][pid].update(state="done")).start(); return self._j({"prompt_id": pid})
        if self.path == "/free": STATE["freed"] += 1; return self._j({})
        if self.path == "/interrupt": STATE["interrupted"].append(json.loads(body or b"{}")); return self._j({})
        if self.path == "/queue": return self._j({})
        self._j({}, 404)

class TS(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = TS(("127.0.0.1", 0), H); cls.port = cls.srv.server_address[1]; threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.c = comfy.Comfy("http://127.0.0.1:%d" % cls.port)
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()

    def test_1_refuses_non_local(self):
        with self.assertRaises(comfy.ComfyError): comfy.Comfy("http://192.168.1.5:8188")
        with self.assertRaises(comfy.ComfyError): comfy.Comfy("http://example.com:8188")

    def test_2_template_pinned_and_validated(self):
        wf, meta = comfy.load_template("trellis2_image_to_mesh")
        f = comfy.fill_template(wf, meta, {"image": "a.png", "prefix": "bench/x", "seed": 5, "target_resolution": 1536})
        self.assertEqual(f["122"]["inputs"]["image"], "a.png"); self.assertEqual(f["94"]["inputs"]["target_resolution"], 1536)
        self.assertEqual(f["18"]["inputs"]["seed"], 42)  # default filled
        for bad in ({"evil": 1}, {"target_resolution": 999}, {"seed": -1}, {"seed": 1.5}, {"image": "../x.png"}, {"prefix": "a:b"}):
            p = {"image": "a.png", "prefix": "p"}; p.update(bad)
            with self.assertRaises(comfy.ComfyError, msg=str(bad)): comfy.fill_template(wf, meta, p)
        with self.assertRaises(comfy.ComfyError): comfy.fill_template(wf, meta, {"prefix": "p"})  # image required
        # no node classes beyond the pinned set can be introduced
        self.assertEqual({n["class_type"] for n in f.values()} & {"ExecuteScript", "PythonNode"}, set())

    def test_3_hash_pin(self):
        d = pathlib.Path(tempfile.mkdtemp()); 
        for e in ("api.json", "meta.json"): shutil.copy(comfy.WF_DIR / ("trellis2_image_to_mesh." + e), d)
        (d / "trellis2_image_to_mesh.api.json").write_text((d / "trellis2_image_to_mesh.api.json").read_text().replace("birefnet", "evil"))
        with self.assertRaises(comfy.ComfyError): comfy.load_template("trellis2_image_to_mesh", d)

    def test_4_run_generation_events_outputs(self):
        STATE["slow"] = False; img = pathlib.Path(tempfile.mkdtemp()) / "r.png"; img.write_bytes(b"\x89PNG fake")
        out = pathlib.Path(tempfile.mkdtemp()); seen = []; ids = []
        r = comfy.run_generation(self.c, "trellis2_image_to_mesh", img, {"seed": 3, "prefix": "t/x"}, out, stage=lambda **k: seen.append(k), vram_sampler=lambda: 7000, on_submit=ids.append)
        self.assertEqual(ids, [r["prompt_id"]]); self.assertEqual(r["peak_vram_mb"], 7000)
        self.assertTrue((out / "x.glb").exists()); self.assertEqual(STATE["prompts"][r["prompt_id"]]["wf"]["122"]["inputs"]["image"], r["image_uploaded_as"])
        self.assertTrue(any(k.get("progress") == "4/12" for k in seen), seen)  # websocket progress received

    def test_5_rejected_workflow_and_cancel_and_free(self):
        with self.assertRaises(comfy.ComfyError): self.c.submit({"122": {"class_type": "LoadImage", "inputs": {"image": "bad"}}})
        STATE["slow"] = True; img = pathlib.Path(tempfile.mkdtemp()) / "r.png"; img.write_bytes(b"x")
        t0 = time.time()
        with self.assertRaises(comfy.Cancelled):
            comfy.run_generation(self.c, "trellis2_image_to_mesh", img, {"prefix": "t/y"}, tempfile.mkdtemp(), stop_cb=lambda: time.time() - t0 > 2)
        self.assertTrue(STATE["interrupted"]); STATE["slow"] = False
        self.c.free(); self.assertGreaterEqual(STATE["freed"], 1)

if __name__ == "__main__": unittest.main()
