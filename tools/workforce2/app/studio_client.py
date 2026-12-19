"""Supported local automation client for the installed Studio (stdlib only). Uses the same HTTP API the UI uses, with the per-launch token Studio writes to reports/.studio-token.
  python studio_client.py health
  python studio_client.py submit --brief brief.txt [--asset-id CS-0003] [--wait 5400]   -> submits via POST /api/jobs/submit_brief, polls /api/pipeline_jobs, writes reports/e2e/<job_id>/evidence.json
  python studio_client.py stage --path DIR --id ID [--kind candidate|job] [--name N]        -> POST /api/unity/send_to_playground
  python studio_client.py build-playground [--wait 900]                                    -> POST /api/unity/build_playground, waits for a NEW shots status, prints it"""
import argparse, json, pathlib, sys, time, urllib.request
WF = pathlib.Path(__file__).resolve().parent.parent; BASE = "http://127.0.0.1:8765"
def tok(): return (WF / "reports" / ".studio-token").read_text(encoding="utf-8").strip()
def call(path, body=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers={"X-Studio-Token": tok(), "Content-Type": "application/json"}, method="GET" if body is None else "POST")
    with urllib.request.urlopen(r, timeout=60) as x: return json.loads(x.read())
def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd"); sp.add_parser("health"); s = sp.add_parser("submit")
    st = sp.add_parser("stage"); st.add_argument("--path", required=True); st.add_argument("--id", required=True); st.add_argument("--kind", default="candidate"); st.add_argument("--name"); st.add_argument("--status", default="experimental")
    bp = sp.add_parser("build-playground"); bp.add_argument("--wait", type=int, default=900)
    rp = sp.add_parser("reprocess"); rp.add_argument("--source", required=True); rp.add_argument("--asset-id", required=True); rp.add_argument("--category", default="medium_prop"); rp.add_argument("--wait", type=int, default=2400)
    s.add_argument("--brief", required=True); s.add_argument("--asset-id"); s.add_argument("--profile", default="automatic"); s.add_argument("--wait", type=int, default=0)
    a = ap.parse_args(); ev = {"client": "studio_client.py", "api": BASE, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if a.cmd == "stage":
        r = call("/api/unity/send_to_playground", {"path": a.path, "id": a.id, "kind": a.kind, "name": a.name or a.id, "status": a.status}); print(json.dumps([x["id"] for x in r["staged_assets"]])); return
    if a.cmd == "reprocess":   # POST /api/jobs/reprocess_source, wait for the engine; prints one JSON line with the job dir and verdict
        r = call("/api/jobs/reprocess_source", {"source_glb": a.source, "asset_id": a.asset_id, "category": a.category}); jid = r["job_id"]; t0 = time.time(); j = None
        while time.time() - t0 < a.wait:
            j = next((x for x in call("/api/pipeline_jobs")["jobs"] if x.get("job_id") == jid), None)
            if j and j["state"] in ("completed", "failed"): break
            time.sleep(10)
        print(json.dumps({"job_id": jid, "dir": r["dir"], "state": (j or {}).get("state"), "verdict": (j or {}).get("verdict")})); return
    if a.cmd == "build-playground":
        sf = WF / "reports" / "unity" / "playground-shots-status.json"; before = sf.stat().st_mtime if sf.exists() else 0
        print(json.dumps(call("/api/unity/build_playground", {}))); t0 = time.time()
        while time.time() - t0 < a.wait:
            time.sleep(10)
            if sf.exists() and sf.stat().st_mtime > before:
                j = json.loads(sf.read_text(encoding="utf-8-sig"))
                if j.get("result") != "running": print(json.dumps({"build": call("/api/unity")["status_files"].get("playground-status"), "shots": j}, indent=1)); return
        print("timeout waiting for playground shots"); sys.exit(1)
    if a.cmd == "health":
        m = call("/api/monitor"); print(json.dumps({"app": m.get("app"), "worker": m.get("worker"), "gpu": m.get("gpu")}, indent=1)); return
    ev["monitor_before"] = call("/api/monitor").get("app")
    r = call("/api/jobs/submit_brief", {"brief": pathlib.Path(a.brief).read_text(encoding="utf-8"), "profile": a.profile, "overrides": ({"asset_id": a.asset_id} if a.asset_id else {})}); ev["submit_response"] = r; jid = r["job_id"]; print("submitted", jid, flush=True)
    out = WF / "reports" / "e2e" / jid; out.mkdir(parents=True, exist_ok=True); t0 = time.time(); last = None; ev["timeline"] = []
    while a.wait and time.time() - t0 < a.wait:
        j = next((x for x in call("/api/pipeline_jobs")["jobs"] if x.get("job_id") == jid), None)
        if j:
            sig = (j["state"], tuple((s["name"], s["status"], s["attempts"]) for s in j["stages"]))
            if sig != last: last = sig; ev["timeline"].append({"t": round(time.time() - t0, 1), "state": j["state"], "stages": [[s["name"], s["status"], s["attempts"]] for s in j["stages"]]}); print(ev["timeline"][-1], flush=True)
            ev["final"] = j
            if j["state"] in ("completed", "failed"): break
        (out / "evidence.json").write_text(json.dumps(ev, indent=1), encoding="utf-8"); time.sleep(10)
    ev["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S"); ev["job_dir"] = r.get("dir"); (out / "evidence.json").write_text(json.dumps(ev, indent=1), encoding="utf-8")
    jd = pathlib.Path(r["dir"]) / "job.json"
    if jd.exists(): (out / "job.json").write_bytes(jd.read_bytes())
    print("done", ev.get("final", {}).get("state"))
if __name__ == "__main__": main()
