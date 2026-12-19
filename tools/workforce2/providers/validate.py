"""Install-and-validate orchestrator for one provider (stdlib only; run with the provider venv's python).

  python validate.py --provider skintokens --repo <checkout> --uv <uv.exe> [--upto 6b] [--cpu-shim] [--example ...] [--marionette ...]

Runs gates in GATE_ORDER, one fresh process each, stops at the first failure. A failure is classified (diagnose.py); if a bounded
automatic recovery exists and has not already failed for the same failure signature (ledger), it is applied once and the gate re-run once.
Writes <out>/validation.json after every step and providers/state/<name>/state.json (latest), recovery ledger, and on a GPU run a lock file."""
import argparse, json, os, sys, time, subprocess, pathlib, platform
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import diagnose, registry  # noqa: E402

DIST = {"box": "python-box", "cv2": "opencv-python", "yaml": "pyyaml", "PIL": "pillow", "sklearn": "scikit-learn", "fast_simplification": "fast-simplification"}


def say(m): print(time.strftime("[%H:%M:%S] ") + m, flush=True)


def run_gate(args, gid, mesh=None, ref=None):
    n = gid.rstrip("ab"); cmd = [sys.executable, str(HERE / "gates.py"), "--provider", args.provider, "--repo", args.repo, "--gate", n, "--out", args.out]
    if mesh: cmd += ["--mesh", str(mesh)]
    if ref: cmd += ["--ref", str(ref)]
    if getattr(args, "baseline", None) and n == "7": cmd += ["--baseline", args.baseline]
    if args.cpu_shim: cmd.append("--cpu-shim")
    env = dict(os.environ); env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1,localhost"; env["PYTHONWARNINGS"] = "ignore"
    t0 = time.time(); log = pathlib.Path(args.out) / ("gate%s.log" % gid)
    with open(log, "w", encoding="utf-8") as lf:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=lf, text=True, env=env)
    res = None
    for line in p.stdout.splitlines():
        if line.startswith("GATE_JSON "): res = json.loads(line[10:])
    if res is None:
        tail = log.read_text(encoding="utf-8", errors="replace")[-3000:]
        res = {"status": "fail", "error": tail or "no output", "exit_code": p.returncode}
    res["seconds"] = round(time.time() - t0, 1); res["log"] = str(log)
    return res


def constraints(spec, path):
    lines = ["%s==%s" % (k, v) for k, v in spec.get("pins", {}).items() if k != "torch"]
    t = spec.get("torch")
    if t: lines += ["torch==%s+%s" % (t["version"], t["cuda_tag"])]
    pathlib.Path(path).write_text("\n".join(lines) + "\n", encoding="ascii"); return path


def recover(args, spec, diag):
    r = diag["recovery"]; s = r["strategy"]; a = r["args"]; py = sys.executable; cons = constraints(spec, pathlib.Path(args.out) / "constraints.txt")
    uv = lambda *x: subprocess.run([args.uv, "pip", "install", "--python", py] + list(x), capture_output=True, text=True)
    if s == "pip_install":
        p = uv(DIST.get(a["package"], a["package"]), "-c", str(cons)); return p.returncode == 0, (p.stdout + p.stderr)[-500:]
    if s == "pin_known_version":
        fix = spec.get("known_fixes", {}).get("%s:%s" % (a["module"], a["symbol"]))
        if not fix:  # a pin mismatch reported by gate 1 names the package in 'module'
            pkg = a["module"]; want = spec.get("pins", {}).get(pkg)
            if a["symbol"] != "pinned" or not want: return False, "no known compatible version recorded for %s:%s" % (a["module"], a["symbol"])
            fix = {"package": pkg, "version": want}
        p = uv("%s==%s" % (fix["package"], fix["version"]), "-c", str(cons)); return p.returncode == 0, (p.stdout + p.stderr)[-500:]
    if s == "reinstall_torch_cuda":
        if args.cpu_shim: return False, "not applicable in sandbox"
        t = spec["torch"]; p = uv("--reinstall", "torch==" + t["version"], "--index-url", t["index"]); return p.returncode == 0, (p.stdout + p.stderr)[-500:]
    if s == "apply_patch":
        pf = HERE / args.provider / spec["patch"]["file"]
        subprocess.run(["git", "-C", args.repo, "checkout", "--quiet", "--"] + spec["patch"]["files"], capture_output=True)
        p = subprocess.run(["git", "-C", args.repo, "apply", "--whitespace=nowarn", str(pf)], capture_output=True, text=True); return p.returncode == 0, (p.stdout + p.stderr)[-500:]
    if s == "set_no_proxy":
        return False, "NO_PROXY is already set for every gate process; proxy interference persists (check system proxy settings)"
    if s == "redownload_checkpoint":
        p = subprocess.run([py, "download.py", "--model"], cwd=args.repo, capture_output=True, text=True); return p.returncode == 0, (p.stdout + p.stderr)[-500:]
    return False, "unknown strategy " + s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True); ap.add_argument("--repo", required=True); ap.add_argument("--uv", default="uv")
    ap.add_argument("--out"); ap.add_argument("--upto", default="6b"); ap.add_argument("--cpu-shim", action="store_true")
    ap.add_argument("--example"); ap.add_argument("--marionette"); ap.add_argument("--state-dir"); ap.add_argument("--baseline", help="deform.json of the existing Studio rig for gate 7")
    args = ap.parse_args(); spec = json.loads((HERE / args.provider / "provider.json").read_text(encoding="utf-8"))
    args.repo = str(pathlib.Path(args.repo).resolve())
    args.out = args.out or str(HERE.parent / "reports" / "providers" / args.provider / time.strftime("%Y%m%d-%H%M%S")); pathlib.Path(args.out).mkdir(parents=True, exist_ok=True)
    sdir = pathlib.Path(args.state_dir or (HERE / "state" / args.provider)); sdir.mkdir(parents=True, exist_ok=True)
    ledger = diagnose.Ledger(sdir / "recovery.json")
    example = pathlib.Path(args.example or (pathlib.Path(args.repo) / "examples" / "giraffe.glb")); mar = pathlib.Path(args.marionette) if args.marionette else None
    rep = {"provider": args.provider, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "sandbox_cpu_shim": args.cpu_shim, "host": platform.platform(),
           "upstream_commit": spec["upstream"]["commit"], "gates": {}, "recoveries": []}
    plan = {"1": None, "2": None, "3": None, "4": (example, None), "6a": None, "5": (mar, None), "6b": None, "7": None, "8": None}
    order = [g for g in registry.GATE_ORDER if g in plan]; order = order[:order.index(args.upto) + 1]

    def save():
        rep["result"] = registry.derive_state(True, rep["gates"], sandbox=args.cpu_shim); rep["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        (pathlib.Path(args.out) / "validation.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
        if not args.cpu_shim: (sdir / "state.json").write_text(json.dumps({**rep["result"], "report": str(pathlib.Path(args.out) / "validation.json"), "updated": rep["updated"]}, indent=1), encoding="utf-8")

    for gid in order:
        mesh = ref = None
        if gid == "4": mesh = example
        if gid == "5":
            if not mar: rep["gates"][gid] = {"status": "skipped", "note": "no Marionette mesh given"}; save(); break
            mesh = mar
        if gid == "6a": mesh = pathlib.Path(args.out) / (example.stem + ".rigged.glb"); ref = example
        if gid == "6b": mesh = pathlib.Path(args.out) / (mar.stem + ".rigged.glb"); ref = mar
        if gid == "7": mesh = pathlib.Path(args.out) / (mar.stem + ".rigged.glb"); ref = mar
        if gid == "8": mesh = mar; ref = pathlib.Path(args.out) / (mar.stem + ".rigged.glb")
        say("GATE %s  %s ..." % (gid, registry.GATE_NAMES[gid]))
        res = run_gate(args, gid, mesh, ref); tries = 0
        while res["status"] == "fail":
            dg = diagnose.classify(res.get("error", ""), res.get("exit_code")); res["diagnosis"] = dg
            say("GATE %s FAILED  [%s] %s" % (gid, dg["class"], dg["detail"][:200]))
            if not dg["auto"] or tries >= 1: break
            st = dg["recovery"]["strategy"]
            if ledger.failed_before(dg["signature"], st):
                res["diagnosis"]["skipped_recovery"] = "%s already failed for this signature; not repeating" % st; say("  recovery %s already failed before for this failure; not repeating" % st); break
            say("  recovery: %s %s" % (st, dg["recovery"]["args"])); ok, note = recover(args, spec, dg); tries += 1
            rep["recoveries"].append({"gate": gid, "class": dg["class"], "strategy": st, "args": dg["recovery"]["args"], "applied": ok, "note": note[-300:]})
            if not ok: ledger.record(dg["signature"], dg["class"], st, dg["recovery"]["args"], "failed_to_apply", note); break
            res2 = run_gate(args, gid, mesh, ref)
            ledger.record(dg["signature"], dg["class"], st, dg["recovery"]["args"], "resolved" if res2["status"] != "fail" else "did_not_resolve", "")
            res = res2
        rep["gates"][gid] = res; save()
        if res["status"] == "pass": say("GATE %s passed (%.0fs)" % (gid, res["seconds"]))
        elif res["status"] == "skipped": say("GATE %s skipped: %s" % (gid, res.get("note", "")))
        else: break
        if gid == "1" and not args.cpu_shim:  # lock exactly what passed gate 1 on this machine
            p = subprocess.run([args.uv, "pip", "freeze", "--python", sys.executable], capture_output=True, text=True)
            if p.returncode == 0: (sdir / ("lock-%s.txt" % sys.platform)).write_text(p.stdout, encoding="utf-8")
    rep["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S"); save()
    r = rep["result"]; say("RESULT state=%s level=%s%s" % (r["state"], r["level"], ("  BLOCKER gate %s [%s]: %s" % (r["blocker"]["gate"], r["blocker"]["class"], r["blocker"]["next_step"])) if r["blocker"] else ""))
    say("report: " + str(pathlib.Path(args.out) / "validation.json"))
    sys.exit(0 if not r["blocker"] else 1)


if __name__ == "__main__":
    main()
