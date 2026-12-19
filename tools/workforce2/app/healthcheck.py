"""Local dependency health check. Every item is an ACTUAL probe on the machine it runs on (not a file-exists guess where a probe is possible).
python healthcheck.py --config config.json --out reports/healthcheck.json [--gpu-probe]
--gpu-probe additionally starts the workforce ComfyUI, checks it answers /system_stats reporting a CUDA device, and stops it again (only the process it started)."""
import argparse, json, os, pathlib, re, shutil, subprocess, sys, time, urllib.request
HERE = pathlib.Path(__file__).resolve().parent; WF = HERE.parent
sys.path.insert(0, str(HERE))
ap = argparse.ArgumentParser(); ap.add_argument("--config", default=str(WF / "config.json")); ap.add_argument("--out", default=str(WF / "reports" / "healthcheck.json")); ap.add_argument("--gpu-probe", action="store_true"); a = ap.parse_args()
cfg = json.load(open(a.config)); R = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "host": os.environ.get("COMPUTERNAME"), "checks": []}


def check(name, fn):
    t = time.time()
    try: ok, detail = fn()
    except Exception as e: ok, detail = False, "exception: %r" % e
    R["checks"].append({"name": name, "ok": bool(ok), "detail": detail, "seconds": round(time.time() - t, 2)}); print(("PASS " if ok else "FAIL ") + name + ": " + str(detail)[:200], flush=True)


def http_json(url, timeout=4):
    with urllib.request.urlopen(url, timeout=timeout) as r: return json.loads(r.read())


def vfile():
    try: return json.loads((WF / "VERSION.json").read_text(encoding="utf-8"))
    except Exception: return {}


check("version file", lambda: (bool(vfile().get("commit")), vfile()))
def studio_stamp():
    p = WF / "reports" / "studio-startup.json"; s = json.loads(p.read_text(encoding="utf-8")); same = s["version"].get("commit") == vfile().get("commit")
    return same, {"running_commit": s["version"].get("commit"), "installed_commit": vfile().get("commit"), "pid": s.get("pid"), "started": s.get("started")}
check("studio server runs installed commit (startup stamp)", studio_stamp)
def studio_port():
    import socket
    s = socket.socket(); s.settimeout(2)
    try: s.connect(("127.0.0.1", 8765)); return True, "port 8765 accepting connections"
    finally: s.close()
check("studio server listening", studio_port)
def worker():
    import importlib; sys.path.insert(0, str(WF / "studio")); sys.path.insert(0, str(WF / "blender"))
    for m in ("worker", "comfy_worker", "character_stage", "comfy", "gpusched"): importlib.import_module(m)
    return True, "worker, comfy_worker, character_stage, comfy, gpusched import"
check("production modules import (same code the worker uses)", worker)
def paths():
    out = {}
    for k in ("workspace", "concepts_root", "library_root"):
        p = pathlib.Path(cfg[k]); p.mkdir(parents=True, exist_ok=True); t = p / ".hc_write_test"; t.write_text("x"); t.unlink(); out[k] = "writable"
    return True, out
check("production directories writable", paths)
def disk():
    f = shutil.disk_usage(cfg["workspace"]).free / 1e9; return f >= cfg["limits"]["min_free_disk_gb"], "%.1f GB free (minimum %s)" % (f, cfg["limits"]["min_free_disk_gb"])
check("disk space", disk)
def blender():
    o = subprocess.run([cfg["blender_exe"], "--background", "--factory-startup", "--python-expr", "import bpy,sys;print('BPY',bpy.app.version_string);sys.exit(0)"], capture_output=True, text=True, timeout=120)
    m = re.search(r"BPY (\S+)", o.stdout); return bool(m) and o.returncode == 0, "Blender %s executes Python headless" % (m.group(1) if m else "?")
check("Blender runs headless", blender)
def numpy_in_blender():
    o = subprocess.run([cfg["blender_exe"], "--background", "--factory-startup", "--python-expr", "import numpy,mathutils;print('NP',numpy.__version__)"], capture_output=True, text=True, timeout=120)
    m = re.search(r"NP (\S+)", o.stdout); return bool(m), "numpy %s inside Blender (rigging needs it)" % (m.group(1) if m else "missing")
check("Blender python has numpy", numpy_in_blender)
def quadric_decimator():
    out = WF / "reports" / "vendor-check.json"
    subprocess.run([cfg["blender_exe"], "--background", "--factory-startup", "--python", str(WF / "blender" / "vendor_check.py"), "--", str(out)], capture_output=True, text=True, timeout=300)
    r = json.loads(out.read_text(encoding="utf-8")); return bool(r.get("ok")), {k: r.get(k) for k in ("decimator", "source_tris", "result_tris", "target_tris", "seconds", "error")}
check("quadric decimator loads in Blender (vendor.lock.json; fix: 44 - Install Blender vendor packages.cmd)", quadric_decimator)
def ollama():
    v = http_json(cfg["ollama_url"] + "/api/version")["version"]; tags = [m["name"] for m in http_json(cfg["ollama_url"] + "/api/tags")["models"]]
    need = {cfg["models"]["planner"], cfg["models"]["vision"]}; return need <= set(tags), {"version": v, "required": sorted(need), "present": tags}
check("workforce Ollama + required models", ollama)
def gpu():
    o = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu", "--format=csv,noheader"], capture_output=True, text=True, timeout=20); return o.returncode == 0 and bool(o.stdout.strip()), o.stdout.strip()
check("GPU visible (nvidia-smi)", gpu)
cc = cfg.get("comfyui") or {}; croot = pathlib.Path(cc.get("root", "")); cui = croot / "portable" / "ComfyUI_windows_portable" / "ComfyUI"
check("ComfyUI installed", lambda: ((cui / "main.py").exists(), str(cui)))
def models():
    names = set()
    for wf in (WF / "comfy" / "workflows").glob("*.json"): names |= set(re.findall(r'([A-Za-z0-9_.\-]+\.(?:safetensors|pth|ckpt|gguf))', wf.read_text(encoding="utf-8", errors="ignore")))
    have = {p.name for p in (cui / "models").rglob("*") if p.is_file()}; missing = sorted(n for n in names if n not in have)
    return not missing, {"referenced_by_workflows": len(names), "missing": missing}
check("TRELLIS workflow model files present", models)
check("SDXL checkpoint present with expected size", lambda: ((cui / "models" / "checkpoints" / "sd_xl_base_1.0.safetensors").exists() and (cui / "models" / "checkpoints" / "sd_xl_base_1.0.safetensors").stat().st_size == 6938078334, "sd_xl_base_1.0.safetensors"))
def config_compat():
    need = ["workspace", "concepts_root", "blender_exe", "ollama_url", "models", "limits", "comfyui", "rigging"]; miss = [k for k in need if k not in cfg]; return not miss, {"missing_keys": miss}
check("config has all keys the current code reads", config_compat)
if a.gpu_probe:
    def probe():
        import comfy; srv = comfy.ComfyServer(cc, lambda m: None); c = srv.start()
        try: st = c.stats()["system"]; dev = c.stats().get("devices") or []; return any("cuda" in str(d.get("type", d)).lower() for d in dev), {"devices": dev, "comfyui_version": st.get("comfyui_version")}
        finally:
            if srv.started_by_us: srv.stop()
    check("ComfyUI starts and reports a CUDA device", probe)

def screenshots():
    o = subprocess.run([sys.executable, str(WF / "app" / "uishot.py")], capture_output=True, text=True, timeout=600); r = json.loads((WF / "reports" / "uishot.json").read_text())
    return bool(r.get("working_variant")), {"variant": r.get("working_variant"), "tabs": {k: [x["status"] for x in v] for k, v in r["tabs"].items()}}
check("automated UI screenshots (headless Edge, no human click)", screenshots)
R["all_ok"] = all(c["ok"] for c in R["checks"]); R["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True); json.dump(R, open(a.out, "w"), indent=1, default=str); print("ALL OK" if R["all_ok"] else "SOME FAILED")
