#!/usr/bin/env python3
"""Headless door validation for Linux players (used by .github/workflows/door-validation.yml).

Same checks as Invoke-DoorValidation.ps1, for a player built with
  -executeMethod ContainmentShift.Door.DoorValidationBuild.Build -csTarget linux -csOut <dir>/DoorTest.x86_64
Runs scenarios as separate processes with separate logs, judges the [DoorTest] / [Door] log lines and writes
results.json and summary.md. Exit code 1 if any check FAILs. Impaired profiles are SIMULATED LOCAL (loopback proxy).

  python3 tools/validation/run_door_validation.py build/DoorTest/DoorTest.x86_64 door-evidence
"""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PLAYER = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else "door-evidence")
os.makedirs(OUT, exist_ok=True)
results = []

# one-way delay ms, +- jitter ms, loss %, optional (stall_after_s, stall_ms). Round-trip is about twice the delay.
PROFILES = {"moderate": (50, 20, 1), "high": (100, 40, 3), "jitter": (30, 30, 0), "loss": (30, 10, 5),
            "stall": (50, 10, 0, 6.0, 500)}

HOST_BASIC = ["players_connected", "host_toggle", "client_toggle_seen_by_host", "simultaneous_single_toggle", "restart_resets_door"]
CLIENT_BASIC = ["sees_host_toggle", "client_toggle", "simultaneous_view_agrees", "range_rejected", "obstruction_rejected"]


def add(scenario, check, status, detail=""):
    results.append({"scenario": scenario, "check": check, "status": status, "detail": detail})
    print(f"{status:8} {scenario:12} {check}  {detail}", flush=True)


def read(path):
    try:
        with open(path, errors="replace") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def start(name, role, scenario, port, expect, scale=1):
    log = os.path.join(OUT, name + ".log")
    args = [PLAYER, "-batchmode", "-nographics", "-logFile", log, "-csDoorRole", role, "-csDoorScenario", scenario,
            "-csDoorPort", str(port), "-csDoorExpect", str(expect), "-csDoorTimeoutScale", str(scale)]
    return {"name": name, "log": log, "proc": subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)}


def proxy(name, listen, target, profile):
    d, j, l, *stall = PROFILES[profile]
    stats = os.path.join(OUT, name + ".proxy.json")
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "udp_impair.py"), "--listen", str(listen), "--target", str(target),
                          "--delay-ms", str(d), "--jitter-ms", str(j), "--loss-pct", str(l), "--seed", "1", "--stats-file", stats]
                         + (["--stall-after", str(stall[0]), "--stall-ms", str(stall[1])] if stall else []),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"name": name, "stats": stats, "proc": p, "cfg": (d, j, l)}


def wait_line(path, pattern, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if re.search(pattern, read(path)):
            return True
        time.sleep(0.5)
    return False


def wait_all(procs, seconds):
    end = time.time() + seconds
    for p in procs:
        left = max(1, end - time.time())
        try:
            p["proc"].wait(timeout=left)
        except subprocess.TimeoutExpired:
            p["proc"].kill()
            p["killed"] = True


def judge(scenario, procs, expected):
    for p in procs:
        text = read(p["log"])
        found = {m.group(1): (m.group(2), m.group(3)) for m in
                 re.finditer(r"\[DoorTest\] RESULT role=\S+ scenario=\S+ name=(\S+) pass=(True|False) detail=([^\r\n]*)", text)}
        for name in expected.get(p["name"], []):
            if name in found:
                add(scenario, p["name"] + ":" + name, "PASS" if found[name][0] == "True" else "FAIL", found[name][1])
            else:
                why = "killed at timeout" if p.get("killed") else "no result line (crash or earlier failure)"
                add(scenario, p["name"] + ":" + name, "FAIL", why + "; see " + os.path.basename(p["log"]))


def state_subset(scenario, host_log, client_log):
    pat = r"\[Door\] state door=.+? role=\S+ client=\d+ open=(True|False) rev=(\d+)"
    host = {(m.group(2), m.group(1)) for m in re.finditer(pat, read(host_log))}
    client = [(m.group(2), m.group(1)) for m in re.finditer(pat, read(client_log))]
    if not host or not client:
        add(scenario, "client_states_subset_of_host_states", "FAIL", "missing state lines")
        return
    extra = sorted({c for c in client if c not in host})
    add(scenario, "client_states_subset_of_host_states", "PASS" if not extra else "FAIL",
        f"host states {sorted(host)}; client-only {extra}")


def host_rejects(scenario, host_log):
    text = read(host_log)
    for reason in ("OutOfRange", "Obstructed"):
        add(scenario, "host_log_reject_" + reason, "PASS" if re.search(r"\[Door\] reject .*reason=" + reason, text) else "FAIL")
    add(scenario, "host_log_reject_simultaneous_loser",
        "PASS" if re.search(r"\[Door\] reject .*reason=(StaleRevision|TooSoon)", text) else "FAIL")


def basic(scenario, players, port, profile=None):
    scale = 3 if profile else 1
    host = start(scenario + "-host", "host", "basic", port, players, scale)
    procs, proxies = [host], []
    if not wait_line(host["log"], r"\[DoorTest\] host started", 120):
        add(scenario, "host_start", "FAIL", "host never logged 'started'")
        wait_all(procs, 5)
        return
    names = [scenario + "-client1"] + [f"{scenario}-observer{i}" for i in range(2, players)]
    for i, name in enumerate(names):
        cport = port
        if profile:
            px = proxy(name, port + 1 + i, port, profile)
            proxies.append(px)
            cport = port + 1 + i
            time.sleep(0.5)
        procs.append(start(name, "client", "basic" if i == 0 else "observer", cport, players, scale))
    wait_all(procs, 300 * scale)
    time.sleep(2.5)   # let proxies flush their stats file
    for px in proxies:
        px["proc"].terminate()
    expected = {host["name"]: HOST_BASIC, names[0]: CLIENT_BASIC}
    for n in names[1:]:
        expected[n] = ["observer_sees_final"]
    judge(scenario, procs, expected)
    host_rejects(scenario, host["log"])
    state_subset(scenario, host["log"], procs[1]["log"])
    for px in proxies:
        check_proxy(scenario, px)


def check_proxy(scenario, px):
    d, j, l = px["cfg"]
    try:
        st = json.load(open(px["stats"]))
    except Exception:
        add(scenario, "proxy_stats_" + px["name"], "FAIL", "no proxy stats file")
        return
    traffic = st["packets_up"] + st["packets_down"]
    add(scenario, "proxy_carried_game_traffic_" + px["name"], "PASS" if traffic > 50 else "FAIL", f"{traffic} packets")
    p50 = st["added_delay_ms"]["p50"] or 0
    add(scenario, "proxy_added_delay_" + px["name"], "PASS" if abs(p50 - d) <= 5 + j else "FAIL",
        f"configured {d}+-{j} ms one-way; measured p50 {p50} p95 {st['added_delay_ms']['p95']}")
    if traffic >= 400:
        obs = st["loss_pct_observed"]
        add(scenario, "proxy_loss_" + px["name"], "PASS" if l / 3 <= obs <= l * 3 else "FAIL", f"configured {l}%; observed {obs}% of {traffic}")
    elif l:
        add(scenario, "proxy_loss_" + px["name"], "NOT RUN", f"only {traffic} packets (<400); loss rate not evaluated")
    m = re.search(r"\[DoorTest\] NET_SUMMARY role=client samples=(\d+) median_ms=(\d+) p95_ms=(\d+)", read(os.path.join(OUT, px["name"] + ".log")))
    if m:
        med = int(m.group(2))
        ok = 2 * d - 20 <= med <= 2 * d + 2 * j + 60
        add(scenario, "ingame_rtt_" + px["name"], "PASS" if ok else "FAIL", f"transport RTT median {med} ms p95 {m.group(3)} ms, expected about {2 * d}")
    else:
        add(scenario, "ingame_rtt_" + px["name"], "FAIL", "client logged no NET_SUMMARY")


def latejoin(port):
    scenario = "latejoin"
    host = start("latejoin-host", "host", "latejoin", port, 2)
    procs = [host]
    if wait_line(host["log"], r"READY_FOR_LATE_CLIENT", 120):
        procs.append(start("latejoin-client", "client", "latejoin", port, 2))
    else:
        add(scenario, "host_ready", "FAIL", "host never reached READY_FOR_LATE_CLIENT")
    wait_all(procs, 240)
    judge(scenario, procs, {"latejoin-host": ["host_open_before_join"], "latejoin-client": ["latejoin_state", "latejoin_pose_snapped"]})


if __name__ == "__main__":
    t0 = time.time()
    basic("basic2", 2, 7777)
    latejoin(7790)
    basic("basic4", 4, 7800)
    basic("moderate", 2, 7820, "moderate")
    basic("high", 2, 7840, "high")
    basic("jitter", 2, 7860, "jitter")
    basic("loss", 2, 7880, "loss")
    basic("stall", 2, 7900, "stall")
    add("all", "real_network", "NOT RUN", "loopback only; impaired profiles are simulated local")
    add("all", "aim_prompt_and_E_key", "NOT RUN", "scripts call RequestToggle directly; check by hand")
    with open(os.path.join(OUT, "results.json"), "w") as f:
        json.dump(results, f, indent=2)
    fails = [r for r in results if r["status"] == "FAIL"]
    with open(os.path.join(OUT, "summary.md"), "w") as f:
        f.write(f"# Door validation (Linux players, headless)\n\nplayer: {PLAYER}\nduration: {time.time() - t0:.0f} s\n\n| scenario | check | result | detail |\n|---|---|---|---|\n")
        for r in results:
            f.write(f"| {r['scenario']} | {r['check']} | {r['status']} | {r['detail'].replace('|', '/')} |\n")
    print(f"\n{len(results)} checks, {len(fails)} FAIL", flush=True)
    sys.exit(1 if fails else 0)
