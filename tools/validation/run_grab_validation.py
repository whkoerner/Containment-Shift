#!/usr/bin/env python3
"""Multi-process grab validation for Linux players (P01-M03-T07..T09; used by .github/workflows/grab-validation.yml).

Player built with -executeMethod ContainmentShift.Grab.GrabValidationBuild.Build -csTarget linux -csOut <dir>/GrabTest.x86_64
Each scenario runs as separate OS processes with separate logs. Verdicts come from "[GrabTest] RESULT" lines plus
cross-process comparisons of "[GrabTest] SETTLE" positions and "[Grab] state" (holder, revision) histories.
Writes results.json and summary.md; exit code 1 if any check FAILs.
Impaired profiles are SIMULATED LOCAL (loopback UDP proxy, tools/validation/udp_impair.py), not a real network.

  python3 tools/validation/run_grab_validation.py build/GrabTest/GrabTest.x86_64 grab-evidence [--only basic2,cycles]
"""
import json, math, os, re, shutil, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PLAYER = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "grab-evidence")
ONLY = None
if "--only" in sys.argv:
    ONLY = set(sys.argv[sys.argv.index("--only") + 1].split(","))
os.makedirs(OUT, exist_ok=True)
results = []

# one-way delay ms, +- jitter ms, loss %, optional (stall_after_s, stall_ms)
PROFILES = {"moderate": (50, 20, 1), "loss": (30, 10, 5), "stall": (50, 10, 0, 14.0, 500)}

EXPECT = {
    "host:basic": ["players_connected", "host_sees_client_holder", "held_object_reaches_hold_point", "carried_object_follows_holder",
                   "non_holder_release_throw_rejected", "grab_while_held_rejected", "host_sees_release", "dropped_object_rests_on_floor",
                   "host_sees_throw", "thrown_object_travels_and_rests", "contested_grab_exactly_one_holder", "dropped_into_target",
                   "no_duplicate_instances", "final_nothing_held", "restart_clears_ownership", "restart_restores_authored_pose"],
    "client:basic": ["client_grab_accepted", "client_view_near_hold_point", "client_view_follows_carry", "duplicate_grab_rejected",
                     "stale_release_rejected", "client_release_accepted", "regrab_after_drop", "client_throw_accepted", "too_heavy_rejected",
                     "out_of_range_rejected", "obstructed_rejected", "passage_grab", "carried_through_passage", "client_sees_object_in_target",
                     "no_duplicate_instances", "final_nothing_held"],
    "client:observer": ["no_duplicate_instances", "final_nothing_held"],
    "host:cycles": ["cycles_host_revision", "cycles_no_foreign_holder", "cycles_no_duplicate_instances"],
    "client:cycles": ["cycles_completed"],
    "host:latejoin": ["host_holds_before_join"],
    "client:latejoin": ["latejoin_holder_state", "latejoin_held_pose", "latejoin_sees_release"],
    "host:disconnect": ["dropper_holds", "disconnect_releases_object", "released_object_falls_and_rests",
                        "rejoin_one_avatar_per_client", "rejoin_can_grab_released_object"],
    "client:dropper": ["dropper_grabbed"],
    "client:rejoin": ["rejoin_sees_free_object", "rejoin_one_avatar_per_client_local", "rejoin_grab"],
    "host:inputhost": ["host_sees_input_grab", "host_final_input_state"],
    "client:input": ["input_aim_targets_prop", "input_E_grabs", "input_E_drops", "input_F_throws"],
}


def add(scenario, check, status, detail=""):
    results.append({"scenario": scenario, "check": check, "status": status, "detail": detail})
    print(f"{status:8} {scenario:14} {check}  {detail}", flush=True)


def read(path):
    try:
        with open(path, errors="replace") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def start(name, role, scenario, port, expect, scale=1, windowed=False):
    log = os.path.join(OUT, name + ".log")
    args = [PLAYER]
    if windowed:
        args += ["-screen-fullscreen", "0", "-screen-width", "960", "-screen-height", "540"]
    else:
        args += ["-batchmode", "-nographics"]
    args += ["-logFile", log, "-csGrabRole", role, "-csGrabScenario", scenario, "-csGrabPort", str(port),
             "-csGrabExpect", str(expect), "-csGrabTimeoutScale", str(scale)]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"name": name, "role": role, "scenario": scenario, "log": log, "proc": proc}


def proxy(name, listen, target, profile):
    d, j, l, *stall = PROFILES[profile]
    stats = os.path.join(OUT, name + ".proxy.json")
    cmd = [sys.executable, os.path.join(HERE, "udp_impair.py"), "--listen", str(listen), "--target", str(target),
           "--delay-ms", str(d), "--jitter-ms", str(j), "--loss-pct", str(l), "--seed", "1", "--stats-file", stats]
    if stall:
        cmd += ["--stall-after", str(stall[0]), "--stall-ms", str(stall[1])]
    return {"name": name, "stats": stats, "proc": subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL),
            "cfg": (d, j, l, stall)}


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
        if p.get("killed_on_purpose"):
            continue
        try:
            p["proc"].wait(timeout=max(1, end - time.time()))
        except subprocess.TimeoutExpired:
            p["proc"].kill()
            p["killed"] = True


def judge(label, procs):
    for p in procs:
        text = read(p["log"])
        found = {}
        for m in re.finditer(r"\[GrabTest\] RESULT role=\S+ scenario=\S+ name=(\S+) pass=(True|False) detail=([^\r\n]*)", text):
            found[m.group(1)] = (m.group(2), m.group(3))
        expected = EXPECT.get(("host" if p["role"] == "host" else "client") + ":" + p["scenario"], [])
        for name, (ok, detail) in found.items():
            add(label, p["name"] + ":" + name, "PASS" if ok == "True" else "FAIL", detail)
        for name in expected:
            if name not in found:
                why = "killed at timeout" if p.get("killed") else "no result line (crash or earlier failure)"
                add(label, p["name"] + ":" + name, "FAIL", why + "; see " + os.path.basename(p["log"]))
        if not p.get("killed_on_purpose"):
            fin = re.search(r"\[GrabTest\] FINISHED role=\S+ scenario=\S+ failed=(True|False)", text)
            code = p["proc"].returncode
            add(label, p["name"] + ":process_finished", "PASS" if fin and code == 0 else "FAIL",
                f"exit={code} finished_line={'yes' if fin else 'no'}")
        for m in re.finditer(r"\[GrabTest\] \S+ (contest|cycle-fail|cycle-note|input-env|input-regrab) ([^\r\n]*)", text):
            print(f"   note {p['name']}: {m.group(1)} {m.group(2)}", flush=True)


SETTLE = re.compile(r"\[GrabTest\] SETTLE role=(\S+) client=(\d+) phase=(\S+) obj=(.+?) holder=\S+ rev=(\d+) settled=(True|False) pos=([-\d.]+),([-\d.]+),([-\d.]+)")
STATE = re.compile(r"\[Grab\] state obj=(.+?) role=\S+ client=\d+ holder=(\S+) rev=(\d+)")


def compare_settles(label, host, clients, tol=0.05):
    def table(p):
        t = {}
        for m in SETTLE.finditer(read(p["log"])):
            t[(m.group(3), m.group(4))] = (float(m.group(7)), float(m.group(8)), float(m.group(9)), m.group(6), m.group(5))
        return t
    h = table(host)
    for c in clients:
        ct = table(c)
        common = sorted(set(h) & set(ct))
        if not common:
            add(label, f"settled_positions_agree:{c['name']}", "FAIL", "no common SETTLE lines")
            continue
        worst, worst_key, unsettled = 0.0, None, []
        for k in common:
            d = math.dist(h[k][:3], ct[k][:3])
            if d > worst:
                worst, worst_key = d, k
            if h[k][3] != "True" or ct[k][3] != "True":
                unsettled.append(k)
        add(label, f"settled_positions_agree:{c['name']}", "PASS" if worst <= tol else "FAIL",
            f"{len(common)} (phase, object) pairs; worst {worst:.3f} m at {worst_key}; tolerance {tol} m" +
            (f"; not still within 15 s: {unsettled}" if unsettled else ""))


def state_subset(label, host, clients):
    hs = {(m.group(1), m.group(2), m.group(3)) for m in STATE.finditer(read(host["log"]))}
    for c in clients:
        cs = [(m.group(1), m.group(2), m.group(3)) for m in STATE.finditer(read(c["log"]))]
        if not hs or not cs:
            add(label, f"client_states_subset_of_host:{c['name']}", "FAIL", "missing [Grab] state lines")
            continue
        extra = sorted({s for s in cs if s not in hs})
        add(label, f"client_states_subset_of_host:{c['name']}", "PASS" if not extra else "FAIL",
            f"{len(cs)} client state lines, {len(hs)} host states; client-only {extra[:5]}")


def host_rejects(label, host, reasons):
    text = read(host["log"])
    for r in reasons:
        add(label, "host_log_reject_" + r, "PASS" if re.search(r"\[Grab\] reject .*reason=" + r + r"\b", text) else "FAIL")


def check_proxy(label, px, need_stall=False):
    d, j, l, stall = px["cfg"]
    try:
        st = json.load(open(px["stats"]))
    except Exception:
        add(label, "proxy_stats_" + px["name"], "FAIL", "no proxy stats file")
        return
    traffic = st["packets_up"] + st["packets_down"]
    add(label, "proxy_carried_traffic_" + px["name"], "PASS" if traffic > 50 else "FAIL", f"{traffic} packets")
    p50 = st["added_delay_ms"]["p50"] or 0
    add(label, "proxy_added_delay_" + px["name"], "PASS" if abs(p50 - d) <= 5 + j else "FAIL",
        f"configured {d}+-{j} ms one-way; measured p50 {p50} p95 {st['added_delay_ms']['p95']} max {st['added_delay_ms']['max']}")
    if l:
        obs = st["loss_pct_observed"]
        if traffic >= 400:
            add(label, "proxy_loss_" + px["name"], "PASS" if l / 3 <= obs <= l * 3 else "FAIL", f"configured {l}%; observed {obs}% of {traffic} packets")
        else:
            add(label, "proxy_loss_" + px["name"], "NOT RUN", f"only {traffic} packets (<400)")
    if stall:
        mx = st["added_delay_ms"]["max"] or 0
        add(label, "proxy_stall_exercised_" + px["name"], "PASS" if mx >= stall[1] * 0.8 else "FAIL",
            f"configured {stall[1]} ms hold at {stall[0]} s; max added delay {mx} ms")


def two_or_four(label, players, port, profile=None):
    scale = 3 if profile else 1
    host = start(label + "-host", "host", "basic", port, players, scale)
    procs, proxies = [host], []
    if not wait_line(host["log"], r"\[GrabTest\] host started", 120):
        add(label, "host_start", "FAIL", "host never logged 'started'")
        wait_all(procs, 5)
        return
    names = [label + "-client1"] + [f"{label}-observer{i}" for i in range(2, players)]
    for i, name in enumerate(names):
        cport = port
        if profile:
            px = proxy(name, port + 1 + i, port, profile)
            proxies.append(px)
            cport = port + 1 + i
            time.sleep(0.5)
        procs.append(start(name, "client", "basic" if i == 0 else "observer", cport, players, scale))
    wait_all(procs, 900 * scale)
    time.sleep(2.5)
    for px in proxies:
        px["proc"].terminate()
    judge(label, procs)
    compare_settles(label, host, procs[1:])
    state_subset(label, host, procs[1:])
    host_rejects(label, host, ["NotHolder", "AlreadyHeld", "AlreadyHolder", "StaleRevision", "TooHeavy", "OutOfRange", "Obstructed"])
    for px in proxies:
        check_proxy(label, px)


def cycles(port):
    host = start("cycles-host", "host", "cycles", port, 2)
    if not wait_line(host["log"], r"\[GrabTest\] host started", 120):
        add("cycles", "host_start", "FAIL", "host never logged 'started'")
    client = start("cycles-client", "client", "cycles", port, 2)
    wait_all([host, client], 900)
    judge("cycles", [host, client])
    state_subset("cycles", host, [client])


def latejoin(port):
    host = start("latejoin-host", "host", "latejoin", port, 2)
    procs = [host]
    if wait_line(host["log"], r"READY_FOR_LATE_CLIENT", 120):
        procs.append(start("latejoin-client", "client", "latejoin", port, 2))
    else:
        add("latejoin", "host_ready", "FAIL", "host never reached READY_FOR_LATE_CLIENT")
    wait_all(procs, 300)
    judge("latejoin", procs)
    if len(procs) > 1:
        compare_settles("latejoin", host, procs[1:])


def disconnect(port):
    host = start("disconnect-host", "host", "disconnect", port, 2)
    procs = [host]
    if not wait_line(host["log"], r"\[GrabTest\] host started", 120):
        add("disconnect", "host_start", "FAIL", "host never logged 'started'")
        wait_all(procs, 5)
        return
    dropper = start("disconnect-dropper", "client", "dropper", port, 2)
    procs.append(dropper)
    if wait_line(dropper["log"], r"HOLDING_READY_TO_DIE", 120):
        dropper["proc"].send_signal(signal.SIGKILL)   # hard crash: no clean disconnect message reaches the host
        dropper["proc"].wait()
        dropper["killed_on_purpose"] = True
        add("disconnect", "dropper_killed_with_sigkill", "PASS", "while holding Toolbox C")
    else:
        add("disconnect", "dropper_ready", "FAIL", "dropper never reported holding")
    if wait_line(host["log"], r"READY_FOR_REJOIN", 240):
        procs.append(start("disconnect-rejoin", "client", "rejoin", port, 2))
    else:
        add("disconnect", "host_ready_for_rejoin", "FAIL", "host never released the object")
    wait_all(procs, 300)
    judge("disconnect", procs)


def inputs(port, windowed):
    label = "input-xvfb" if windowed else "input-headless"
    host = start(label + "-host", "host", "inputhost", port, 2)
    if not wait_line(host["log"], r"\[GrabTest\] host started", 120):
        add(label, "host_start", "FAIL", "host never logged 'started'")
    client = start(label + "-client", "client", "input", port, 2, windowed=windowed)
    wait_all([host, client], 300)
    judge(label, [host, client])


if __name__ == "__main__":
    t0 = time.time()
    plan = [
        ("basic2", lambda: two_or_four("basic2", 2, 7700)),
        ("cycles", lambda: cycles(7720)),
        ("latejoin", lambda: latejoin(7730)),
        ("disconnect", lambda: disconnect(7740)),
        ("basic4", lambda: two_or_four("basic4", 4, 7750)),
        ("input-headless", lambda: add("input-headless", "run", "NOT RUN",
                                       "a -batchmode -nographics player has no window, so the cursor never locks and the prompt/input path is off by design; see input-xvfb")),
        ("input-xvfb", lambda: inputs(7780, True) if os.environ.get("DISPLAY") else add("input-xvfb", "run", "NOT RUN", "no DISPLAY")),
        ("moderate", lambda: two_or_four("moderate", 2, 7800, "moderate")),
        ("loss", lambda: two_or_four("loss", 2, 7820, "loss")),
        ("stall", lambda: two_or_four("stall", 2, 7840, "stall")),
    ]
    for name, fn in plan:
        if ONLY is None or name in ONLY:
            print(f"== {name} ({time.time() - t0:.0f} s)", flush=True)
            fn()
    add("all", "real_network", "NOT RUN", "loopback only; impaired profiles are simulated local")
    add("all", "windows_players", "NOT RUN", "Linux players on a GitHub-hosted runner; not a Windows run")
    with open(os.path.join(OUT, "results.json"), "w") as f:
        json.dump(results, f, indent=2)
    fails = [r for r in results if r["status"] == "FAIL"]
    with open(os.path.join(OUT, "summary.md"), "w") as f:
        f.write(f"# Grab validation (Linux players)\n\nplayer: {PLAYER}\nduration: {time.time() - t0:.0f} s\n"
                f"checks: {len(results)}, FAIL: {len(fails)}\n\n| scenario | check | result | detail |\n|---|---|---|---|\n")
        for r in results:
            f.write(f"| {r['scenario']} | {r['check']} | {r['status']} | {r['detail'].replace('|', '/')} |\n")
    print(f"\n{len(results)} checks, {len(fails)} FAIL", flush=True)
    sys.exit(1 if fails else 0)
