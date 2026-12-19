"""Text-to-image concept sheets with the local SDXL checkpoint through the isolated, localhost-only ComfyUI (API nodes disabled).
    python concept_gen.py --config config.json --prompts prompts.json --out dir [--seeds 3] [--keep-server]
prompts.json: {"id": "CS-0003", "positive_common": "...", "negative": "...", "candidates": [{"name": "A", "text": "..."}, ...], "width": 832, "height": 1216, "steps": 30, "cfg": 6.5}
Output images are CONCEPT REFERENCES for owner approval; nothing is imported into the game."""
import argparse, json, pathlib, sys, time, datetime, random
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import comfy, gpusched
ap = argparse.ArgumentParser(); ap.add_argument("--config", required=True); ap.add_argument("--prompts", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--seeds", type=int, default=2); ap.add_argument("--keep-server", action="store_true"); a = ap.parse_args()
cfg = json.load(open(a.config)); cc = cfg.get("comfyui") or {}; P = json.load(open(a.prompts)); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
logf = open(out / "concept_gen.log", "a", buffering=1)
def log(m):
    s = "[%s] %s" % (datetime.datetime.now().strftime("%H:%M:%S"), m); print(s, flush=True); logf.write(s + "\n")
def workflow(pos, neg, seed, w, h, steps, cfgs, prefix):
    return {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sd_xl_base_1.0.safetensors"}},
            "2": {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": ["1", 1]}}, "3": {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": ["1", 1]}},
            "4": {"class_type": "EmptyLatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
            "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0], "seed": seed, "steps": steps, "cfg": cfgs,
                                                       "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": 1.0}},
            "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}}, "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": prefix}}}
rec = {"id": P.get("id"), "started": datetime.datetime.now().isoformat(timespec="seconds"), "images": [], "model": "sd_xl_base_1.0.safetensors (CreativeML OpenRAIL++-M)"}
srv = comfy.ComfyServer(cc, log)
try:
    rec["ollama_unloaded"] = gpusched.unload_ollama(cfg["ollama_url"], log); time.sleep(2)
    client = srv.start(); rec["server_started_by_workforce"] = srv.started_by_us
    for cand in P["candidates"]:
        for k in range(a.seeds):
            seed = random.Random("%s-%s-%d-%s" % (P.get("id"), cand["name"], k, P.get("seed_salt", ""))).randrange(2 ** 31); prefix = "%s_%s_s%d" % (P.get("id", "concept"), cand["name"], k)
            wf = workflow(P.get("positive_common", "") + ", " + cand["text"], P.get("negative", ""), seed, P.get("width", 832), P.get("height", 1216), P.get("steps", 30), P.get("cfg", 6.5), prefix)
            t0 = time.time(); pid = client.submit(wf); h = client.wait(pid, timeout=900)
            for nid, it in client.output_files(h):
                dest = out / it["filename"]; dest.write_bytes(client.view(it["filename"], it.get("subfolder", ""), it.get("type", "output")))
                rec["images"].append({"candidate": cand["name"], "seed": seed, "file": str(dest), "seconds": round(time.time() - t0, 1)}); log("%s seed %d -> %s (%.1fs)" % (cand["name"], seed, dest.name, time.time() - t0))
    client.free(); rec["ok"] = True
except Exception as e:
    rec["ok"] = False; rec["error"] = repr(e); log("FAILED: %r" % e)
finally:
    if not a.keep_server and srv.started_by_us: log("stop server: " + srv.stop())
    rec["finished"] = datetime.datetime.now().isoformat(timespec="seconds"); json.dump(rec, open(out / "record.json", "w"), indent=1, default=str)
