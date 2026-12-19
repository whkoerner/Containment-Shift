"""Outer benchmark driver (provider venv python). For each mesh: N runs of run_inner.py as a fresh process, sampling nvidia-smi for peak GPU memory used
(whole-GPU, so the baseline other apps hold is recorded and subtracted), checking GPU memory recovery after exit, and comparing run-to-run output.
Usage: python run_bench.py <repo_dir> <out_dir> <runs> mesh1.glb [mesh2.glb ...]   -> out_dir/results.json"""
import sys, os, json, time, subprocess, threading, pathlib, struct
repo, outd, runs = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), int(sys.argv[3]); meshes = [pathlib.Path(m) for m in sys.argv[4:]]
outd.mkdir(parents=True, exist_ok=True); inner = pathlib.Path(__file__).with_name("run_inner.py")
def smi():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total,temperature.gpu,power.draw", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.strip().split(",")
        return [float(x) for x in o]
    except Exception: return None
def glb_info(p):
    try:
        b = open(p, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); sk = j.get("skins", [])
        return {"skins": len(sk), "joints": len(sk[0]["joints"]) if sk else 0, "meshes": len(j.get("meshes", [])), "nodes": len(j.get("nodes", []))}
    except Exception as e: return {"error": str(e)[:100]}
def joints_pos(p):
    try:
        b = open(p, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); nodes = j["nodes"]; sk = j["skins"][0]["joints"]
        return sorted([tuple(round(x, 3) for x in nodes[i].get("translation", [0, 0, 0])) for i in sk])
    except Exception: return None
def say(m): print(time.strftime('[%H:%M:%S] ') + m, flush=True)
report = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "torch": None, "meshes": []}
import torch; report["torch"] = torch.__version__; report["device"] = torch.cuda.get_device_name(0)
for m in meshes:
    entry = {"mesh": str(m), "bytes": m.stat().st_size, "runs": []}
    for r in range(runs):
        base = smi(); out = outd / ("%s.run%d.rigged.glb" % (m.stem, r + 1)); peak = [base[0] if base else 0]; stop = threading.Event(); temps = [0]; pw = [0]
        def sample():
            while not stop.is_set():
                s = smi()
                if s: peak[0] = max(peak[0], s[0]); temps[0] = max(temps[0], s[2]); pw[0] = max(pw[0], s[3])
                time.sleep(0.5)
        say("START %s run %d/%d (loading model + inference can take several minutes; this window is working, do not close it)" % (m.name, r + 1, runs))
        th = threading.Thread(target=sample, daemon=True); th.start(); t0 = time.time()
        lf = open(outd / ("%s.run%d.log" % (m.stem, r + 1)), "w", encoding="utf-8")
        p = subprocess.run([sys.executable, str(inner), str(m), str(out)], cwd=str(repo), stdout=subprocess.PIPE, stderr=lf, text=True, timeout=1800); lf.close()
        p.stderr = open(outd / ("%s.run%d.log" % (m.stem, r + 1)), encoding="utf-8", errors="replace").read()
        wall = round(time.time() - t0, 1); stop.set(); th.join(2); time.sleep(3); after = smi()
        res = {}
        for line in p.stdout.splitlines():
            if line.startswith("RESULT_JSON "): res = json.loads(line[12:])
        res.update({"run": r + 1, "exit_code": p.returncode, "wall_s": wall, "gpu_used_baseline_mb": base[0] if base else None, "gpu_used_peak_mb": peak[0], "gpu_peak_delta_mb": round(peak[0] - (base[0] if base else 0)),
                    "gpu_total_mb": base[1] if base else None, "gpu_used_after_exit_mb": after[0] if after else None, "gpu_recovered": bool(after and base and after[0] <= base[0] + 300), "max_temp_c": temps[0], "max_power_w": pw[0]})
        if out.exists(): res["output"] = glb_info(out); res["joint_positions"] = joints_pos(out)
        if not res.get("ok"): res["stderr_tail"] = p.stderr[-800:]
        entry["runs"].append(res); report_tmp = dict(report); report_tmp["meshes"] = report["meshes"] + [entry]; (outd / "results.json").write_text(json.dumps(report_tmp, indent=1), encoding="utf-8")
        say("DONE  %s run %d ok=%s wall=%ss gpu_peak_delta=%sMB torch_peak=%sMB ram_peak=%sMB recovered=%s %s" % (m.name, r + 1, res.get("ok"), res["wall_s"], res["gpu_peak_delta_mb"], res.get("torch_peak_allocated_mb"), res.get("peak_working_set_mb"), res["gpu_recovered"], (res.get("error") or "")[:160]))
    if len(entry["runs"]) >= 2 and all(x.get("joint_positions") for x in entry["runs"][:2]):
        a, b = entry["runs"][0]["joint_positions"], entry["runs"][1]["joint_positions"]
        entry["repeatable_identical_skeleton"] = a == b; entry["joint_counts"] = [len(a), len(b)]
    report["meshes"].append(entry); (outd / "results.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
report["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S"); (outd / "results.json").write_text(json.dumps(report, indent=1), encoding="utf-8"); print("BENCH_DONE", outd)
