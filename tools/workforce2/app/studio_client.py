"""Supported local automation client for the installed Studio (stdlib only). Uses the same HTTP API the UI uses, with the per-launch token Studio writes to reports/.studio-token.
  python studio_client.py health
  python studio_client.py submit --brief brief.txt [--asset-id CS-0003] [--wait 5400]   -> submits via POST /api/jobs/submit_brief, polls /api/pipeline_jobs, writes reports/e2e/<job_id>/evidence.json"""
import argparse, json, pathlib, sys, time, urllib.request
WF = pathlib.Path(__file__).resolve().parent.parent; BASE = "http://127.0.0.1:8765"
def tok(): return (WF / "reports" / ".studio-token").read_text(encoding="utf-8").strip()
def call(path, body=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers={"X-Studio-Token": tok(), "Content-Type": "application/json"}, method="GET" if body is None else "POST")
    with urllib.request.urlopen(r, timeout=60) as x: return json.loads(x.read())
def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd"); sp.add_parser("health"); s = sp.add_parser("submit")
    s.add_argument("--brief", required=True); s.add_argument("--asset-id"); s.add_argument("--profile", default="automatic"); s.add_argument("--wait", type=int, default=0)
    a = ap.parse_args(); ev = {"client": "studio_client.py", "api": BASE, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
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
