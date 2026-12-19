"""Shared GPU resource helpers: one model family on the GPU at a time (stdlib only)."""
import json, subprocess, urllib.request


def vram_used_mib():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=8).stdout.strip().splitlines()[0]
        return int(o)
    except Exception:
        return None


def vram_total_mib():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=8).stdout.strip().splitlines()[0]
        return int(o)
    except Exception:
        return None


def ollama_loaded(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/ps", timeout=5) as r:
            return [m.get("name") or m.get("model") for m in json.loads(r.read()).get("models", [])]
    except Exception:
        return []


def unload_ollama(url, log=print):
    """Unload every model held by THIS Ollama instance (the workforce-owned one). Never touches other instances/processes."""
    names = ollama_loaded(url)
    for n in names:
        try:
            req = urllib.request.Request(url.rstrip("/") + "/api/generate", data=json.dumps({"model": n, "keep_alive": 0}).encode(), headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=60).read()
            log("unloaded Ollama model %s" % n)
        except Exception as e:
            log("could not unload %s: %r" % (n, e))
    return names
