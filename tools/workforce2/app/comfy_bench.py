"""Real ComfyUI benchmark: one reference image -> mesh. Writes record.json (prompt id, timings, peak VRAM) and the GLB."""
import argparse, json, pathlib, sys, time, datetime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import comfy, gpusched

ap = argparse.ArgumentParser()
ap.add_argument("--config", required=True); ap.add_argument("--image", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--label", default="bench"); ap.add_argument("--seed", type=int, default=56)
ap.add_argument("--target-res", type=int, default=1024); ap.add_argument("--steps-shape", type=int, default=20); ap.add_argument("--steps-structure", type=int, default=12)
ap.add_argument("--keep-server", action="store_true")
a = ap.parse_args()
cfg = json.load(open(a.config)); cc = cfg.get("comfyui") or {}
out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
logf = open(out / "bench.log", "a", buffering=1)
def log(m):
    s = "[%s] %s" % (datetime.datetime.now().strftime("%H:%M:%S"), m); print(s, flush=True); logf.write(s + "\n")
log("== %s image=%s" % (a.label, a.image))
rec = {"label": a.label, "image": a.image, "started": datetime.datetime.now().isoformat(timespec="seconds")}
srv = comfy.ComfyServer(cc, log)
try:
    log("VRAM before (all apps): %s MiB used of %s" % (gpusched.vram_used_mib(), gpusched.vram_total_mib()))
    rec["ollama_unloaded"] = gpusched.unload_ollama(cfg["ollama_url"], log)
    time.sleep(2); rec["vram_before_mib"] = gpusched.vram_used_mib()
    client = srv.start(); rec["server_started_by_workforce"] = srv.started_by_us
    rec["comfy_stats"] = client.stats()["system"]
    rec["vram_idle_server_mib"] = gpusched.vram_used_mib()
    state = {}
    def stage(**k):
        if k.get("node_class") and k.get("node_class") != state.get("c") or k.get("progress") != state.get("p"):
            state.update(c=k.get("node_class"), p=k.get("progress")); log("  node %s %s %s" % (k.get("node"), k.get("node_class"), k.get("progress") or ""))
    r = comfy.run_generation(client, "trellis2_image_to_mesh", a.image, {"seed": a.seed, "steps_shape": a.steps_shape, "steps_structure": a.steps_structure, "target_resolution": a.target_res, "prefix": "bench/" + a.label},
                             out / "comfy", stage=stage, vram_sampler=gpusched.vram_used_mib, on_submit=lambda pid: log("prompt_id %s" % pid))
    rec.update(r); log("generated in %.1fs, peak VRAM (device total used) %s MiB, files: %s" % (r["seconds"], r["peak_vram_mb"], r["files"]))
    client.free(); time.sleep(3); rec["vram_after_free_mib"] = gpusched.vram_used_mib(); log("after /free: VRAM %s MiB" % rec["vram_after_free_mib"])
    rec["ok"] = True
except Exception as e:
    rec["ok"] = False; rec["error"] = repr(e); log("FAILED: %r" % e)
finally:
    if not a.keep_server and srv.started_by_us:
        log("stop server: " + srv.stop()); time.sleep(3); rec["vram_after_stop_mib"] = gpusched.vram_used_mib()
    rec["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    json.dump(rec, open(out / "record.json", "w"), indent=1, default=str)
