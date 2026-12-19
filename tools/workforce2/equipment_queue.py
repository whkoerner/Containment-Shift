"""Unattended equipment production queue (no model, no network). Reads queues/<name>.json = [{"id","family","params"}], runs blender/equipment.py per item in a
fresh process, QA-gated, resumable (done items are skipped when their manifest exists and passed), bounded retries=0 (deterministic: a failure is a spec/geometry bug, not flaky).
usage: python equipment_queue.py queue.json out_dir [--blender PATH]   Blender: --blender, $CS_BLENDER, or the bpy module (python)."""
import json, os, subprocess, sys, pathlib, time
HERE = pathlib.Path(__file__).resolve().parent
def main():
    a = sys.argv[1:]; q = json.load(open(a[0])); out = pathlib.Path(a[1]); out.mkdir(parents=True, exist_ok=True)
    blender = a[a.index("--blender") + 1] if "--blender" in a else os.environ.get("CS_BLENDER")
    cmd0 = [blender, "-b", "--factory-startup", "-P", str(HERE / "blender" / "equipment.py"), "--"] if blender else [sys.executable, str(HERE / "blender" / "equipment.py")]
    summ = []; log = out / "queue.log"
    for it in q:
        d = out / it["id"]; man = d / (it["id"] + ".equipment.json")
        if man.exists() and json.load(open(man)).get("qa", {}).get("pass"): summ.append({"id": it["id"], "status": "skipped_done"}); continue
        d.mkdir(exist_ok=True); sp = d / "spec.json"; json.dump({"family": it["family"], "tag": it["id"], "params": it["params"]}, open(sp, "w"))
        t = time.time(); p = subprocess.run(cmd0 + [str(sp), str(d)], capture_output=True, text=True, timeout=900)
        ok = man.exists() and json.load(open(man)).get("qa", {}).get("pass") is True
        failed = [c["name"] for c in json.load(open(man))["qa"]["checks"] if not c["pass"]] if man.exists() and "qa" in json.load(open(man)) else ["no manifest: " + p.stdout[-200:] + p.stderr[-200:]]
        summ.append({"id": it["id"], "family": it["family"], "status": "approved_geometry_qa" if ok else "failed", "failed_checks": failed, "seconds": round(time.time() - t, 1)})
        open(log, "a").write(time.strftime("%H:%M:%S ") + json.dumps(summ[-1]) + "\n")
    json.dump(summ, open(out / "queue_result.json", "w"), indent=1); print(json.dumps(summ, indent=1)); sys.exit(0 if all(s["status"] != "failed" for s in summ) else 1)
main()
