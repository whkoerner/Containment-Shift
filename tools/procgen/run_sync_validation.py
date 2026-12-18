#!/usr/bin/env python3
"""Multi-process validation of the host-authoritative procedural join (ProcGen_SyncTest.unity; Linux players).

Player built with -executeMethod ContainmentShift.ProcGen.Net.ProcGenSyncSceneBuilder.BuildPlayer -csTarget linux -csOut <dir>/ProcGenSync.x86_64
Every process is a separate headless player on loopback. Judges "[PGSync] host report", "[PGSyncTest] OUTCOME" and
"[PGSync] client=.. FAILED .. builtObjects=N" lines. Writes results.json and summary.md; exit 1 on any FAIL.

  python3 tools/procgen/run_sync_validation.py build/ProcGenSync/ProcGenSync.x86_64 pgsync-evidence
"""
import json, os, re, subprocess, sys, time

PLAYER = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else "pgsync-evidence")
os.makedirs(OUT, exist_ok=True)
results = []


def add(scenario, check, status, detail=""):
    results.append({"scenario": scenario, "check": check, "status": status, "detail": detail})
    print(f"{status:8} {scenario:22} {check}  {detail}", flush=True)


def read(p):
    try:
        return open(p, errors="replace").read()
    except FileNotFoundError:
        return ""


def start(name, role, port, expect, extra=()):
    log = os.path.join(OUT, name + ".log")
    args = [PLAYER, "-batchmode", "-nographics", "-logFile", log, "-pgsRole", role, "-pgsPort", str(port), "-pgsExpect", str(expect), *extra]
    return {"name": name, "log": log, "proc": subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)}


def wait_line(path, pattern, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if re.search(pattern, read(path)):
            return True
        time.sleep(0.3)
    return False


def finish(procs, seconds=240):
    end = time.time() + seconds
    for p in procs:
        try:
            p["proc"].wait(timeout=max(1, end - time.time()))
        except subprocess.TimeoutExpired:
            p["proc"].kill()
            p["killed"] = True


def run(scenario, port, host_extra, clients, stagger=0.0):
    """clients: list of (extra args, expected outcome dict)."""
    expect = 1 + len(clients)
    host = start(scenario + "-host", "host", port, expect, host_extra)
    procs = [host]
    if not wait_line(host["log"], r"READY_FOR_CLIENTS", 120):
        add(scenario, "host_ready", "FAIL", "host never generated; see " + os.path.basename(host["log"]))
        finish(procs, 5)
        return
    m = re.search(r"\[PGSync\] host ticket (.*) geometry=(\S+) objects=(\d+)", read(host["log"]))
    add(scenario, "host_generated_and_built", "PASS" if m and int(m.group(3)) > 0 else "FAIL", m.group(0)[14:] if m else "no ticket line")
    for i, (extra, _) in enumerate(clients):
        procs.append(start(f"{scenario}-client{i + 1}", "client", port, expect, extra))
        if stagger:
            time.sleep(stagger)
    finish(procs)
    host_text = read(host["log"])
    reports = {int(r.group(1)): r.group(2) for r in re.finditer(r"\[PGSync\] host report client=(\d+) (.*)", host_text)}
    for i, (extra, want) in enumerate(clients):
        p = procs[i + 1]
        text = read(p["log"])
        out = re.search(r"\[PGSyncTest\] OUTCOME client=(\d+) state=(\S+) verdict=(\S+) via=(\S*) geometry=(\S+)", text)
        name = p["name"]
        if not out:
            add(scenario, name + ":outcome", "FAIL", ("killed at timeout" if p.get("killed") else "no OUTCOME line") + "; see " + os.path.basename(p["log"]))
            continue
        cid, state, verdict, via = int(out.group(1)), out.group(2), out.group(3), out.group(4)
        ok = state == want["state"] and verdict == want["verdict"] and (want.get("via") is None or via == want["via"])
        add(scenario, name + ":outcome", "PASS" if ok else "FAIL",
            f"state={state} verdict={verdict} via={via}; expected {want}")
        rep = reports.get(cid, "")
        if want["state"] == "Ready":
            add(scenario, name + ":geometry_matches_host", "PASS" if "matchesHost=True" in rep else "FAIL", rep or "host got no report")
        else:
            built = re.search(r"FAILED verdict=\S+ .*builtObjects=(\d+)", text)
            add(scenario, name + ":nothing_built_after_rejection", "PASS" if built and built.group(1) == "0" else "FAIL",
                built.group(0)[:160] if built else "no FAILED line")
            add(scenario, name + ":host_told_of_rejection", "PASS" if "verdict=" + want["verdict"] in rep else "FAIL", rep or "host got no report")
    fetchers = sum(1 for extra, want in clients if want.get("via") == "manifest" or want["verdict"] in ("BadHash", "TooLarge"))
    sends = len(re.findall(r"\[PGSync\] host send manifest", host_text))
    if fetchers:
        add(scenario, "host_manifest_sends", "PASS" if sends >= fetchers else "FAIL", f"{sends} sends for {fetchers} fetching client(s)")
    else:
        add(scenario, "no_manifest_download_needed", "PASS" if sends == 0 else "FAIL", f"{sends} sends; every client regenerated from the seed")


READY_REGEN = {"state": "Ready", "verdict": "Match", "via": "regenerated"}
READY_FETCH = {"state": "Ready", "verdict": "Accepted", "via": "manifest"}

if __name__ == "__main__":
    t0 = time.time()
    port = 7900
    for arch in ("pump_annex", "research_wing", "deep_plant"):
        port += 10
        run("match2-" + arch, port, ("-pgArchetype", arch, "-pgMaster", "42"), [((), READY_REGEN)])
    run("four-players-staggered", 7950, ("-pgArchetype", "deep_plant", "-pgMaster", "7"), [((), READY_REGEN)] * 3, stagger=4.0)
    run("diverged-client-fetches", 7960, ("-pgArchetype", "research_wing",), [(("-pgsDiverge",), READY_FETCH)])
    run("generator-mismatch-fetches", 7970, (), [(("-pgsGenerator", "pg-0.0.9"), READY_FETCH)])
    run("mixed-session", 7980, ("-pgArchetype", "deep_plant"), [((), READY_REGEN), (("-pgsDiverge",), READY_FETCH)])
    run("incompatible-catalog-refused", 7990, (), [(("-pgsCatalog", "content-9.9.9"), {"state": "Failed", "verdict": "IncompatibleCatalog"})])
    run("corrupted-manifest-rejected", 8000, ("-pgsCorrupt",), [(("-pgsDiverge",), {"state": "Failed", "verdict": "BadHash"})])
    run("oversized-manifest-rejected", 8010, ("-pgsOversize",), [(("-pgsDiverge",), {"state": "Failed", "verdict": "TooLarge"})])
    add("all", "real_network", "NOT RUN", "loopback only")
    add("all", "dynamic_objects_in_generated_facility", "NOT RUN", "this scene has no doors or props; they stay host-owned NetworkObjects by design")
    json.dump(results, open(os.path.join(OUT, "results.json"), "w"), indent=2)
    fails = [r for r in results if r["status"] == "FAIL"]
    with open(os.path.join(OUT, "summary.md"), "w") as f:
        f.write(f"# ProcGen multiplayer join (Linux players, loopback)\n\nduration: {time.time() - t0:.0f} s, checks: {len(results)}, FAIL: {len(fails)}\n\n| scenario | check | result | detail |\n|---|---|---|---|\n")
        for r in results:
            f.write(f"| {r['scenario']} | {r['check']} | {r['status']} | {r['detail'].replace('|', '/')} |\n")
    print(f"\n{len(results)} checks, {len(fails)} FAIL", flush=True)
    sys.exit(1 if fails else 0)
