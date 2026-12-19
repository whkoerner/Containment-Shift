"""ComfyUI backend adapter for the Workforce 2.0 worker (stdlib only).

Talks to a LOCAL ComfyUI server through its documented HTTP + WebSocket API:
  /system_stats /upload/image /prompt /queue /history /view /interrupt /free /ws
Pinned, hash-checked workflow templates are filled through a validated slot table; callers can never inject
arbitrary nodes. The server is only ever started with --listen 127.0.0.1 --disable-api-nodes.
"""
import json, os, time, uuid, socket, base64, struct, hashlib, threading, subprocess, pathlib
import urllib.request, urllib.parse, urllib.error

LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
WF_DIR = pathlib.Path(__file__).resolve().parent.parent / "comfy" / "workflows"


class ComfyError(Exception):
    pass


class Cancelled(ComfyError):
    pass


# ----------------------------------------------------------------------------------------------- workflow templates
def load_template(template_id, wf_dir=None):
    d = pathlib.Path(wf_dir or WF_DIR)
    api_p, meta_p = d / (template_id + ".api.json"), d / (template_id + ".meta.json")
    raw = api_p.read_bytes()
    meta = json.loads(meta_p.read_text())
    if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
        raise ComfyError("workflow template %s does not match its pinned hash; refusing to run it" % template_id)
    return json.loads(raw), meta


def fill_template(wf, meta, params):
    """Return a copy of wf with validated parameter values written into the declared slots only."""
    wf = json.loads(json.dumps(wf))
    slots = meta["slots"]
    for name, val in params.items():
        if name not in slots:
            raise ComfyError("unknown workflow parameter %r (allowed: %s)" % (name, sorted(slots)))
        s = slots[name]
        if s["type"] == "int":
            if isinstance(val, bool) or not isinstance(val, (int, float)) or int(val) != val:
                raise ComfyError("parameter %s must be an integer" % name)
            val = int(val)
            if val < s["min"] or val > s["max"]:
                raise ComfyError("parameter %s=%s outside %s..%s" % (name, val, s["min"], s["max"]))
            if s.get("choices") and val not in s["choices"]:
                raise ComfyError("parameter %s must be one of %s" % (name, s["choices"]))
        elif s["type"] == "str":
            if not isinstance(val, str) or len(val) > s.get("max_len", 128) or not val or any(ch in val for ch in '\\:*?"<>|\x00'):
                raise ComfyError("parameter %s is not an acceptable string" % name)
            if ".." in val:
                raise ComfyError("parameter %s must not contain '..'" % name)
        for nid, inp in s["where"]:
            wf[nid]["inputs"][inp] = val
    for nid, n in wf.items():  # fill defaults for unset slots; refuse leftover placeholders
        for k, v in list(n["inputs"].items()):
            if isinstance(v, str) and v.startswith("@"):
                slot = slots.get(v[1:])
                if slot is None or "default" not in slot:
                    raise ComfyError("workflow parameter %s was not provided" % v[1:])
                n["inputs"][k] = slot["default"]
    return wf


# ----------------------------------------------------------------------------------------------- websocket (RFC 6455 client, text frames only)
class WSEvents(threading.Thread):
    def __init__(self, host, port, client_id, callback):
        super().__init__(daemon=True)
        self.host, self.port, self.client_id, self.callback = host, port, client_id, callback
        self.stop_flag = False; self.connected = threading.Event(); self.error = None

    def _read(self, sock, n):
        buf = b""
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("closed")
            buf += chunk
        return buf

    def run(self):
        try:
            s = socket.create_connection((self.host, self.port), timeout=10)
            key = base64.b64encode(os.urandom(16)).decode()
            req = ("GET /ws?clientId=%s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nOrigin: http://%s:%d\r\n\r\n") % (self.client_id, self.host, self.port, key, self.host, self.port)
            s.sendall(req.encode())
            hdr = b""
            while b"\r\n\r\n" not in hdr:
                hdr += s.recv(1)
            if b" 101 " not in hdr.split(b"\r\n")[0]:
                raise ConnectionError("websocket upgrade refused: %r" % hdr[:80])
            s.settimeout(2.0); self.connected.set()
            while not self.stop_flag:
                try:
                    b1, b2 = self._read(s, 2)
                except socket.timeout:
                    continue
                op, ln = b1 & 0x0F, b2 & 0x7F
                if ln == 126: ln = struct.unpack(">H", self._read(s, 2))[0]
                elif ln == 127: ln = struct.unpack(">Q", self._read(s, 8))[0]
                payload = self._read(s, ln) if ln else b""
                if op == 1:
                    try: self.callback(json.loads(payload.decode("utf-8", "replace")))
                    except Exception: pass
                elif op == 9:  # ping -> pong (client frames are masked)
                    mask = os.urandom(4)
                    s.sendall(bytes([0x8A, 0x80 | len(payload)]) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))
                elif op == 8:
                    break
            s.close()
        except Exception as e:
            self.error = repr(e)

    def stop(self):
        self.stop_flag = True


# ----------------------------------------------------------------------------------------------- client
class Comfy:
    def __init__(self, base="http://127.0.0.1:8188", timeout=30):
        u = urllib.parse.urlparse(base)
        if u.hostname not in LOCAL_HOSTS:
            raise ComfyError("ComfyUI must be on localhost (got %s); refusing" % u.hostname)
        self.base, self.host, self.port = base.rstrip("/"), u.hostname, u.port or 80
        self.client_id = uuid.uuid4().hex; self.timeout = timeout

    def _req(self, method, path, data=None, headers=None, timeout=None):
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            body = e.read()[:3000].decode("utf-8", "replace")
            raise ComfyError("HTTP %d on %s: %s" % (e.code, path, body))
        except (urllib.error.URLError, socket.timeout, ConnectionError) as e:
            raise ComfyError("cannot reach ComfyUI at %s: %r" % (self.base, e))

    def get_json(self, path, **kw): return json.loads(self._req("GET", path, **kw))

    def post_json(self, path, obj, **kw):
        raw = self._req("POST", path, data=json.dumps(obj).encode(), headers={"Content-Type": "application/json"}, **kw)
        return json.loads(raw) if raw.strip() else {}

    def alive(self):
        try: self.get_json("/system_stats", timeout=3); return True
        except ComfyError: return False

    def stats(self): return self.get_json("/system_stats")

    def upload_image(self, path, name=None):
        path = pathlib.Path(path); name = name or path.name
        b = "----cs" + uuid.uuid4().hex
        body = (("--%s\r\nContent-Disposition: form-data; name=\"image\"; filename=\"%s\"\r\nContent-Type: image/png\r\n\r\n" % (b, name)).encode()
                + path.read_bytes() + ("\r\n--%s\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--%s--\r\n" % (b, b)).encode())
        r = json.loads(self._req("POST", "/upload/image", data=body, headers={"Content-Type": "multipart/form-data; boundary=" + b}, timeout=120))
        return r["name"]

    def submit(self, workflow):
        try:
            r = self.post_json("/prompt", {"prompt": workflow, "client_id": self.client_id})
        except ComfyError as e:
            raise ComfyError("workflow rejected by ComfyUI: %s" % e)
        if "prompt_id" not in r:
            raise ComfyError("no prompt_id in response: %r" % (r,))
        return r["prompt_id"]

    def queue(self): return self.get_json("/queue")

    def history(self, pid):
        return self.get_json("/history/%s" % pid).get(pid)

    def cancel(self, pid=None):
        """Remove a pending prompt and interrupt it if it is the one running."""
        try:
            if pid: self.post_json("/queue", {"delete": [pid]})
        except ComfyError: pass
        q = self.queue()
        running = [x[1] for x in q.get("queue_running", [])]
        if pid is None or pid in running:
            self.post_json("/interrupt", {"prompt_id": pid} if pid else {})

    def free(self):
        """Ask ComfyUI to unload all models and free cached memory (releases VRAM without stopping the server)."""
        return self.post_json("/free", {"unload_models": True, "free_memory": True})

    def view(self, filename, subfolder="", ftype="output"):
        q = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": ftype})
        return self._req("GET", "/view?" + q, timeout=300)

    def output_files(self, entry):
        files = []
        for nid, out in (entry.get("outputs") or {}).items():
            for key, lst in out.items():
                if isinstance(lst, list):
                    for it in lst:
                        if isinstance(it, dict) and it.get("filename"):
                            files.append((nid, it))
        return files

    def wait(self, pid, on_event=None, stop_cb=None, timeout=3600, poll=2.0):
        """Block until the prompt finishes. on_event(dict) receives websocket events; stop_cb() -> True cancels the job."""
        ws = WSEvents(self.host, self.port, self.client_id, lambda m: on_event and on_event(m)); ws.start()
        t0 = time.time()
        try:
            while True:
                if stop_cb and stop_cb():
                    self.cancel(pid); raise Cancelled("cancelled on request")
                h = self.history(pid)
                if h:
                    st = h.get("status", {})
                    if st.get("status_str") == "error":
                        msgs = [m for m in st.get("messages", []) if m[0] == "execution_error"]
                        raise ComfyError("ComfyUI execution error: %s" % (json.dumps(msgs[-1][1])[:1500] if msgs else st))
                    if st.get("completed") or h.get("outputs"):
                        return h
                if time.time() - t0 > timeout:
                    self.cancel(pid); raise ComfyError("workflow timed out after %ds" % timeout)
                time.sleep(poll)
        finally:
            ws.stop()


# ----------------------------------------------------------------------------------------------- server lifecycle (workforce-owned only)
def exe_of(pid):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Process -Id %d -ErrorAction Stop).Path" % pid], capture_output=True, text=True, timeout=20)
        return r.stdout.strip()
    except Exception:
        return ""


class ComfyServer:
    """Starts/stops the isolated portable ComfyUI. Stops ONLY a process this workforce started (pid file + exact exe path)."""
    FLAGS = ["--windows-standalone-build", "--listen", "127.0.0.1", "--disable-api-nodes", "--disable-auto-launch"]

    def __init__(self, cfg, log=print):
        self.c = cfg; self.log = log
        self.root = pathlib.Path(cfg["root"]); self.port = int(cfg.get("port", 8188))
        self.pr = self.root / "portable" / "ComfyUI_windows_portable"
        self.py = self.pr / "python_embeded" / "python.exe"
        self.pidf = self.root / "comfyui.pid"
        self.client = Comfy("http://127.0.0.1:%d" % self.port)
        self.started_by_us = False

    def installed(self): return self.py.exists()

    def start(self, wait_s=240):
        if self.client.alive():
            if self.started_by_us: return self.client  # our own server, already up (reused across attempts of a round)
            self.log("ComfyUI already running on port %d (attached; will not be stopped by the workforce)" % self.port); return self.client
        if not self.installed(): raise ComfyError("ComfyUI is not installed at %s" % self.py)
        io = self.root / "io"; logs = self.root / "logs"
        for d in (io / "input", io / "output", io / "temp", logs): d.mkdir(parents=True, exist_ok=True)
        args = [str(self.py), "-s", "ComfyUI\\main.py"] + self.FLAGS + ["--port", str(self.port),
                "--input-directory", str(io / "input"), "--output-directory", str(io / "output"), "--temp-directory", str(io / "temp")]
        env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8")
        flags = 0x08000000 | 0x00000200 if os.name == "nt" else 0  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP (worker restart must not kill it, stop is explicit)
        so = open(logs / "comfyui.out.log", "ab"); se = open(logs / "comfyui.err.log", "ab")
        p = subprocess.Popen(args, cwd=str(self.pr), stdout=so, stderr=se, env=env, creationflags=flags)
        self.pidf.write_text(str(p.pid)); self.started_by_us = True
        t0 = time.time()
        while time.time() - t0 < wait_s:
            if self.client.alive(): self.log("ComfyUI started (pid %d) in %.0fs" % (p.pid, time.time() - t0)); return self.client
            if p.poll() is not None: raise ComfyError("ComfyUI exited during start (code %s); see %s" % (p.returncode, logs / "comfyui.err.log"))
            time.sleep(2)
        raise ComfyError("ComfyUI did not come up within %ds" % wait_s)

    def stop(self):
        if not self.pidf.exists(): return "no pid file"
        try: pid = int(self.pidf.read_text().strip())
        except Exception: return "bad pid file"
        exe = exe_of(pid)
        if exe and pathlib.Path(exe).resolve() == self.py.resolve():
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            self.pidf.unlink(missing_ok=True); self.started_by_us = False; return "stopped pid %d" % pid
        self.pidf.unlink(missing_ok=True)
        return "recorded pid is not our ComfyUI; nothing stopped"


# ----------------------------------------------------------------------------------------------- one end-to-end generation
def run_generation(client, template_id, image_path, params, out_dir, stage=None, vram_sampler=None, stop_cb=None, on_submit=None, wf_dir=None, timeout=3600):
    """Upload image, run the pinned workflow, download outputs. Returns a record with prompt id, timings and peak VRAM."""
    out_dir = pathlib.Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    wf, meta = load_template(template_id, wf_dir)
    stage = stage or (lambda *a, **k: None)
    name = client.upload_image(image_path, "cs_%s_%s" % (int(time.time()), pathlib.Path(image_path).name))
    p = dict(params); p["image"] = name
    wf = fill_template(wf, meta, p)
    classes = {nid: n["class_type"] for nid, n in wf.items()}
    peak = {"mb": 0}; node_t = {}; cur = {"node": None, "t": time.time(), "progress": None}; events = []
    stop_s = threading.Event()

    def sample():
        while not stop_s.is_set():
            try:
                v = vram_sampler() if vram_sampler else None
                if v: peak["mb"] = max(peak["mb"], v)
            except Exception: pass
            stop_s.wait(1.0)
    threading.Thread(target=sample, daemon=True).start()

    def on_event(m):
        t, d = m.get("type"), m.get("data") or {}
        if t == "executing":
            now = time.time()
            if cur["node"] is not None:
                node_t[cur["node"]] = round(node_t.get(cur["node"], 0) + now - cur["t"], 2)
            cur["node"], cur["t"], cur["progress"] = d.get("node"), now, None
            if d.get("node") is not None:
                stage(node=d.get("node"), node_class=classes.get(d.get("node")), progress=None)
        elif t == "progress":
            cur["progress"] = "%s/%s" % (d.get("value"), d.get("max"))
            stage(node=d.get("node") or cur["node"], node_class=classes.get(d.get("node") or cur["node"]), progress=cur["progress"])
        if len(events) < 400 and t in ("execution_start", "execution_cached", "execution_error", "execution_success", "executing"):
            events.append({"t": round(time.time(), 2), "type": t, "node": d.get("node")})

    t0 = time.time()
    try:
        pid = client.submit(wf)
        if on_submit: on_submit(pid)
        h = client.wait(pid, on_event=on_event, stop_cb=stop_cb, timeout=timeout)
    finally:
        stop_s.set()
    seconds = round(time.time() - t0, 1)
    files = []
    for nid, it in client.output_files(h):
        data = client.view(it["filename"], it.get("subfolder", ""), it.get("type", "output"))
        dest = out_dir / it["filename"]; dest.write_bytes(data); files.append(str(dest))
    json.dump({"workflow": wf, "history_status": h.get("status")}, open(out_dir / "comfy_run.json", "w"), indent=1, default=str)
    return {"prompt_id": pid, "template": template_id, "template_sha256": meta["sha256"], "seconds": seconds, "peak_vram_mb": peak["mb"],
            "node_seconds": {"%s:%s" % (k, classes.get(k)): v for k, v in node_t.items()}, "files": files, "params": params, "image_uploaded_as": name}
