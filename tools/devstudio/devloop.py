"""Containment Shift local developer, minimal version (Game Development Studio foundation).
One approved task x one local model at a time, in an ISOLATED clone + git worktree on branch localdev/<task>-<model>-<stamp>:
  retrieve knowledge (FTS5) -> baseline (acceptance must FAIL, regression must PASS) -> model proposes schema-validated search/replace edits on
  allow-listed files only -> fixed test commands -> bounded repair with the failure output -> commit on success -> morning report.
Software-enforced limits: the model never chooses commands, paths outside the allow-list, or tests; acceptance tests are restored from the
trusted install before every run; nothing is pushed or merged; resource checks (GPU temperature, disk, asset worker) pause the loop;
a STOP file ends it after the current step. Known risk (recorded): tests execute model-written code inside the worktree.
    python devloop.py [--once] [--task T002] [--model qwen2.5-coder:14b] [--fixture]"""
import argparse, json, os, pathlib, re, shutil, subprocess, sys, time, urllib.request

HERE = pathlib.Path(__file__).resolve().parent; WF = HERE.parent / "workforce2" if (HERE.parent / "workforce2").exists() else HERE.parent
sys.path.insert(0, str(HERE)); import knowledge
EDIT_SCHEMA = {"type": "object", "required": ["analysis", "edits"], "properties": {"analysis": {"type": "string"}, "edits": {"type": "array", "items": {
    "type": "object", "required": ["path", "search", "replace"], "properties": {"path": {"type": "string"}, "search": {"type": "string"}, "replace": {"type": "string"}}}}}}
RULES = """You are the Containment Shift local developer. These rules are enforced by software:
- Change ONLY the allowed files. Each edit is an exact search/replace: `search` must be copied character-for-character from the CURRENT file shown below and must occur exactly once. Keep `search` short (a few lines) but unique.
- Keep all existing behaviour. The acceptance test and the regression tests must pass. You cannot edit any test.
- Make the smallest correct change. No new dependencies, no network, no subprocess, no file deletion.
- Reply with JSON only: {"analysis": "<reasoning, brief>", "edits": [{"path": "<allowed path>", "search": "<exact existing text>", "replace": "<new text>"}]}"""


def sh(args, cwd, timeout=600):
    p = subprocess.run([str(a) for a in args], cwd=str(cwd), capture_output=True, text=True, timeout=timeout, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    return p.returncode, (p.stdout + p.stderr)


def git(cwd, *args, timeout=900):
    rc, out = sh(["git", *args], cwd, timeout)
    if rc: raise RuntimeError("git %s failed: %s" % (" ".join(args[:3]), out[-600:]))
    return out


class Report:
    def __init__(self, root):
        self.dir = root / "reports"; self.dir.mkdir(parents=True, exist_ok=True); self.stamp = time.strftime("%Y%m%d-%H%M%S")
        self.r = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs": [], "events": [], "max_gpu_temp_c": None}; self.t0 = time.time()
    def ev(self, msg):
        line = "%s %s" % (time.strftime("%H:%M:%S"), msg); print(line, flush=True); self.r["events"].append(line); self.save()
    def save(self):
        self.r["elapsed_min"] = round((time.time() - self.t0) / 60, 1); p = self.dir / ("run-%s.json" % self.stamp); tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.r, indent=1), encoding="utf-8"); tmp.replace(p)


def local_opener():
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a): raise ValueError("redirect refused")
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())   # localhost only, never a proxy


class ModelOutputError(Exception):
    def __init__(self, stats, msg): super().__init__(msg); self.stats = stats


def parse_response(res, seconds):
    """Ollama /api/chat result -> (parsed JSON, stats). Raises ModelOutputError with diagnostics (done_reason, thinking/content sizes)."""
    msg = res.get("message") or {}; content = (msg.get("content") or "").strip(); thinking = msg.get("thinking") or ""
    stats = {"seconds": seconds, "eval_tokens": res.get("eval_count"), "prompt_tokens": res.get("prompt_eval_count"), "done_reason": res.get("done_reason"),
             "thinking_chars": len(thinking), "content_chars": len(content),
             "tok_per_s": round(res["eval_count"] / (res["eval_duration"] / 1e9), 1) if res.get("eval_duration") and res.get("eval_count") else None}
    if not content: raise ModelOutputError(stats, "empty answer (done_reason=%s, thinking %d chars)" % (stats["done_reason"], len(thinking)))
    try: return json.loads(content), stats
    except ValueError: raise ModelOutputError(stats, "answer is not JSON: %r" % content[:200])


def ask(cfg, model, messages, opts=None):
    opts = opts or {}; body = {"model": model, "stream": False, "format": EDIT_SCHEMA, "keep_alive": "10m", "messages": messages,
                               "options": {"num_ctx": opts.get("num_ctx", cfg["num_ctx"]), "temperature": cfg["temperature"]}}
    if opts.get("think") is not None: body["think"] = opts["think"]
    req = urllib.request.Request(cfg["ollama_url"].rstrip("/") + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.time()
    with local_opener().open(req, timeout=cfg["call_timeout_s"]) as r: res = json.loads(r.read())
    return parse_response(res, round(time.time() - t, 1))


def model_server(cfg, model, rep):
    """(ok, reason). Ensures the PRIVATE workforce Ollama answers (asks the installed Studio to start it if needed) and has the model."""
    def tags():
        with local_opener().open(cfg["ollama_url"].rstrip("/") + "/api/tags", timeout=10) as r: return [m["name"] for m in json.loads(r.read())["models"]]
    try: names = tags()
    except Exception:
        try:
            sys.path.insert(0, str(WF / "app")); import studio_client; rep.ev("model server down; asking Studio to start the private Ollama: %s" % studio_client.call("/api/ollama/ensure", {}))
            time.sleep(5); names = tags()
        except Exception as e: return False, "private Ollama at %s unreachable (%r)" % (cfg["ollama_url"], e)
    if model not in names and model + ":latest" not in names: return False, "model %s not installed (have: %s)" % (model, ", ".join(names))
    return True, "ok"


def unload(cfg, model):
    try:
        req = urllib.request.Request(cfg["ollama_url"].rstrip("/") + "/api/generate", json.dumps({"model": model, "keep_alive": 0}).encode(), {"Content-Type": "application/json"})
        local_opener().open(req, timeout=60).read()
    except Exception: pass


def resources(cfg, rep, root):
    """(ok, reason). Never raises: a failing probe is reported, not fatal."""
    try:
        rc, out = sh(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"], root, 20)
        if rc == 0:
            t = int(out.split()[0]); rep.r["max_gpu_temp_c"] = max(rep.r["max_gpu_temp_c"] or 0, t)
            if t >= cfg["gpu_temp_pause_c"]: return False, "GPU %d C >= %d C" % (t, cfg["gpu_temp_pause_c"])
    except Exception: pass
    free = shutil.disk_usage(str(root)).free / 1e9
    if free < cfg["min_free_disk_gb"]: return False, "disk %.1f GB free < %d GB" % (free, cfg["min_free_disk_gb"])
    if cfg.get("pause_if_asset_worker_running"):
        try:
            sys.path.insert(0, str(WF / "app")); import studio_client
            w = studio_client.call("/api/state").get("worker") or {}
            if w.get("running"): return False, "asset production worker is running (GPU reserved for assets)"
        except Exception: pass   # Studio not running -> no asset worker started through it
    return True, "ok"


def ensure_clone(cfg, root, rep):
    repo = root / "repo"
    if not (repo / ".git").exists():
        rep.ev("cloning %s (%s) into isolated %s" % (cfg["repo_url"], cfg["base_branch"], repo))
        git(root, "clone", "--no-tags", "--single-branch", "-b", cfg["base_branch"], cfg["repo_url"], str(repo))
        git(repo, "config", "user.name", "Containment Shift Local Developer"); git(repo, "config", "user.email", "localdev@localhost")
    else: git(repo, "fetch", "--no-tags", "origin", cfg["base_branch"])
    return repo, git(repo, "rev-parse", "origin/" + cfg["base_branch"]).strip()


def run_tests(cfg, wt, files):
    rc, out = sh([sys.executable, HERE / "run_tests.py", *[wt / f for f in files]], wt, cfg["test_timeout_s"])
    return rc == 0, out.replace(str(wt), "<worktree>")[-3000:]


def restore_trusted(task, wt):
    """Acceptance tests come from the trusted install, never from the worktree the model influences."""
    for f in task["acceptance"]:
        src = HERE.parent.parent / f if (HERE.parent.parent / f).exists() else HERE / pathlib.Path(f).relative_to("tools/devstudio")
        (wt / f).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, wt / f)


def apply_edits(wt, task, edits):
    allowed = {a.replace("\\", "/") for a in task["allowed_files"]}; done = []
    if not isinstance(edits, list) or not edits: return False, "no edits proposed"
    for i, e in enumerate(edits):
        p = str(e.get("path", "")).replace("\\", "/"); p = p[2:] if p.startswith("./") else p
        if p.startswith("/") or ":" in p or ".." in p.split("/"): return False, "edit %d: path %r must be a plain repository-relative path" % (i + 1, p)
        if p not in allowed: return False, "edit %d: path %r is not in the allowed files %s" % (i + 1, p, sorted(allowed))
        f = wt / p; txt = f.read_text(encoding="utf-8"); n = txt.count(e.get("search") or "\0\0")
        if n != 1: return False, "edit %d: `search` text occurs %d times in %s (must be exactly once, copied verbatim from the current file)" % (i + 1, n, p)
        txt = txt.replace(e["search"], e["replace"], 1)
        if p.endswith(".py"):
            try: compile(txt, p, "exec")
            except SyntaxError as se:
                L = txt.splitlines(); a, b = max(0, (se.lineno or 1) - 7), min(len(L), (se.lineno or 1) + 5)
                region = "\n".join("%4d| %s" % (k + 1, L[k]) for k in range(a, b))
                return False, "edit %d makes %s invalid Python: %s (line %s). The file would look like this after your edit (check indentation; `replace` must contain complete lines with their exact leading spaces, and must keep any lines of `search` that you did not intend to delete):\n%s" % (i + 1, p, se.msg, se.lineno, region)
        f.write_text(txt, encoding="utf-8"); done.append(p)
    return True, "applied %d edit(s) to %s" % (len(edits), sorted(set(done)))


def prompt(task, wt, kdb, feedback):
    know = knowledge.query(kdb, task["title"] + " " + task.get("keywords", "") + " " + task["objective"], k=5, budget=5000)
    files = "\n\n".join("### FILE %s (current content)\n```\n%s\n```" % (f, (wt / f).read_text(encoding="utf-8")[:16000]) for f in task["allowed_files"])
    tests = "\n\n".join("### ACCEPTANCE TEST %s (read-only)\n```\n%s\n```" % (f, (wt / f).read_text(encoding="utf-8")[:6000]) for f in task["acceptance"])
    kn = "\n\n".join("### KNOWLEDGE %s [%s]\n%s" % (k["path"], k["kind"], k["text"]) for k in know)
    msg = "TASK %s: %s\nOBJECTIVE: %s\nALLOWED FILES: %s\n\n%s\n\n%s\n\n%s" % (task["id"], task["title"], task["objective"], ", ".join(task["allowed_files"]), kn, files, tests)
    if feedback: msg += "\n\n### PREVIOUS ATTEMPT FAILED - fix this\n" + feedback
    return [{"role": "system", "content": RULES}, {"role": "user", "content": msg}], [k["path"] for k in know]


def attempt_task(cfg, root, repo, base, task, model, rep, ask_fn, deadline):
    slug = re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-"); stamp = time.strftime("%Y%m%d-%H%M%S"); branch = "localdev/%s-%s-%s" % (task["id"], slug, stamp)
    wt = root / "wt" / ("%s-%s-%s" % (task["id"], slug, stamp)); git(repo, "worktree", "add", "-b", branch, str(wt), base)
    run = {"task": task["id"], "title": task["title"], "model": model, "branch": branch, "worktree": str(wt), "base": base[:10], "attempts": [], "result": "started"}
    rep.r["runs"].append(run); rep.save()   # run["_same"] counts identical rejections (anti-repetition)
    restore_trusted(task, wt); kdb = root / "knowledge.db"; knowledge.build(wt, kdb)
    ok_a, out_a = run_tests(cfg, wt, task["acceptance"]); ok_r, out_r = run_tests(cfg, wt, task["regression"])
    run["baseline"] = {"acceptance_fails_as_required": not ok_a, "regression_passes": ok_r}
    if ok_a: run["result"] = "skipped: acceptance already passes on base (task invalid or already solved)"; rep.save(); return run
    if not ok_r: run["result"] = "blocked: regression fails on base: " + out_r[-400:]; rep.save(); return run
    feedback = "Baseline acceptance failure (this is what you must fix):\n" + out_a[-2000:]
    for n in range(1, cfg["max_attempts"] + 1):
        if time.time() > deadline or (root / "STOP").exists(): run["result"] = "stopped (time budget or STOP file)"; break
        while True:
            ok, why = resources(cfg, rep, root)
            if ok: break
            rep.ev("paused: " + why); time.sleep(60)
            if time.time() > deadline or (root / "STOP").exists(): run["result"] = "stopped while paused: " + why; rep.save(); return run
        git(wt, "checkout", "HEAD", "--", *task["allowed_files"]); restore_trusted(task, wt)
        msgs, used = prompt(task, wt, kdb, feedback); a = {"n": n, "knowledge": used}; run["attempts"].append(a); rep.ev("%s %s attempt %d: asking model" % (task["id"], model, n))
        opts = run.setdefault("model_opts", {"num_ctx": cfg["num_ctx"], "think": cfg.get("think")}); a["opts"] = dict(opts)
        try: out, stats = ask_fn(cfg, model, msgs, opts); a["model"] = stats; a["analysis"] = str(out.get("analysis", ""))[:1500]
        except ModelOutputError as e:   # the model answered but unusably: adapt this model's options, then retry
            a["model"] = e.stats; a["error"] = str(e); st = e.stats
            if st.get("done_reason") == "length" and opts["num_ctx"] < 32768: opts["num_ctx"] = min(32768, opts["num_ctx"] * 2); a["adapted"] = "num_ctx -> %d" % opts["num_ctx"]
            elif opts.get("think") is not False: opts["think"] = False; a["adapted"] = "think -> false"
            rep.ev("  unusable answer: %s; %s" % (str(e)[:140], a.get("adapted", "no further adaptation"))); rep.save(); feedback = feedback; continue
        except Exception as e:
            a["error"] = "model call failed: %r" % e; rep.ev("  " + a["error"][:200]); rep.save()
            if ask_fn is ask:
                ok, why = model_server(cfg, model, rep)
                if not ok: run["result"] = "blocked: " + why; rep.save(); return run
            continue
        a["proposed"] = [{k: str(v)[:1500] for k, v in e.items()} for e in (out.get("edits") or []) if isinstance(e, dict)][:6]
        ok, why = apply_edits(wt, task, out.get("edits")); a["apply"] = why[:3000]
        if not ok:
            sig = why.split(". The file would look")[0]; reps = run.setdefault("_same", {}); reps[sig] = reps.get(sig, 0) + 1
            feedback = "Your edits were REJECTED: %s" % why
            if reps[sig] >= 2: feedback += "\nYou already made this exact mistake %d times. Do something DIFFERENT: choose a different, smaller `search` anchor and rewrite `replace` as complete, correctly indented lines." % reps[sig]
            rep.ev("  rejected: " + why[:160]); rep.save()
            if reps[sig] >= 3: run["result"] = "FAIL: stopped after the same rejection 3 times (%s)" % sig[:120]; rep.save(); return run
            continue
        restore_trusted(task, wt); a["diff"] = git(wt, "diff", "--", *task["allowed_files"])[-4000:]
        ok_a, out_a = run_tests(cfg, wt, task["acceptance"]); ok_r, out_r = run_tests(cfg, wt, task["regression"]); a["acceptance_pass"], a["regression_pass"] = ok_a, ok_r
        if ok_a and ok_r:
            git(wt, "add", "--", *task["allowed_files"], *task["acceptance"])
            git(wt, "commit", "-m", "localdev(%s): %s\n\nModel %s, attempt %d. Acceptance %s and regression %s pass (run_tests.py). Not reviewed; never merged automatically."
                % (task["id"], task["title"][:90], model, n, ",".join(task["acceptance"]), ",".join(task["regression"])))
            run["commit"] = git(wt, "rev-parse", "HEAD").strip(); run["result"] = "PASS"; rep.ev("%s %s PASS on attempt %d -> %s" % (task["id"], model, n, branch)); rep.save(); return run
        feedback = "Your change was applied but tests FAILED.\nYour diff:\n%s\nAcceptance output:\n%s\nRegression output:\n%s" % (a["diff"][-1500:], out_a[-1500:], "" if ok_r else out_r[-1000:])
        rep.ev("  tests failed (acceptance %s, regression %s)" % (ok_a, ok_r)); rep.save()
    if run["result"] == "started": run["result"] = "FAIL after %d attempts (work kept on %s, uncommitted)" % (len(run["attempts"]), branch)
    rep.save(); return run


def morning(rep, cfg, root):
    R = rep.r; rows = ["| Task | Model | Result | Attempts | Model time | tok/s | Branch / commit |", "|---|---|---|---|---|---|---|"]
    for r in R["runs"]:
        secs = sum((a.get("model") or {}).get("seconds") or 0 for a in r["attempts"]); tps = [(a.get("model") or {}).get("tok_per_s") for a in r["attempts"] if (a.get("model") or {}).get("tok_per_s")]
        rows.append("| %s | %s | %s | %d | %.0f s | %s | `%s` %s |" % (r["task"], r["model"], r["result"][:70], len(r["attempts"]), secs, (sum(tps) / len(tps)) if tps else "-", r["branch"], (r.get("commit") or "")[:10]))
    passed = [r for r in R["runs"] if r["result"] == "PASS"]
    md = ["# Local developer morning report - %s" % R["started"], "", "Runtime %.1f min. Max GPU temperature %s C. Base %s @ %s. Models: %s." % (R["elapsed_min"], R["max_gpu_temp_c"], cfg["base_branch"], str(R.get("base", "?"))[:10], ", ".join(sorted({r["model"] for r in R["runs"]}) or cfg["models"])), "",
          "**Verified** = the acceptance test (written before the run, fails on base) and the regression tests pass in the isolated worktree, and the result is committed. Nothing was pushed or merged. Every PASS needs human review before integration.", "", *rows, "",
          "## Verified (%d)" % len(passed)] + ["- %s with %s: commit `%s` on `%s`" % (r["task"], r["model"], r["commit"][:10], r["branch"]) for r in passed] + ["", "## Not verified / blocked"] + \
         ["- %s with %s: %s" % (r["task"], r["model"], r["result"]) for r in R["runs"] if r["result"] != "PASS"] + ["", "## Human decisions required", "- Review the PASS diffs (`git -C %s show <commit>`) and decide whether to integrate them. The local developer never merges." % (root / "repo"),
          "", "## Events", *["- " + e for e in R["events"][-60:]]]
    p = rep.dir / ("morning-%s.md" % rep.stamp); p.write_text("\n".join(md), encoding="utf-8")
    try: (WF / "reports").mkdir(exist_ok=True); shutil.copyfile(p, WF / "reports" / "devstudio-morning.md")
    except Exception: pass
    return p


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", default=str(HERE / "config.json")); ap.add_argument("--task"); ap.add_argument("--model"); ap.add_argument("--fixture", action="store_true")
    ap.add_argument("--repo-url"); ap.add_argument("--work-root"); a = ap.parse_args()
    cfg = json.loads(pathlib.Path(a.config).read_text(encoding="utf-8")); cfg["repo_url"] = a.repo_url or cfg["repo_url"]
    root = pathlib.Path(a.work_root or cfg.get("work_root") or (WF / "devstudio-work")); root.mkdir(parents=True, exist_ok=True)
    if (root / "STOP").exists(): (root / "STOP").rename(root / ("STOP.consumed-%s" % time.strftime("%Y%m%d-%H%M%S")))
    rep = Report(root); deadline = time.time() + cfg["max_hours"] * 3600; ask_fn = ask
    if os.name == "nt":   # keep the laptop from idle-sleeping while this process runs (no admin needed; released when it exits)
        try: import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
        except Exception: pass
    if a.fixture:
        import fixture; ask_fn = fixture.ask; cfg["models"] = ["fixture"]
    tasks = sorted(json.loads((HERE / "backlog.json").read_text(encoding="utf-8"))["tasks"], key=lambda t: t["priority"])
    tasks = [t for t in tasks if not a.task or t["id"] == a.task]; models = [a.model] if a.model else cfg["models"]
    repo, base = ensure_clone(cfg, root, rep); rep.r["base"] = base; rep.ev("base %s; %d task(s) x %d model(s)" % (base[:10], len(tasks), len(models)))
    for model in models:   # model-major order: one model stays loaded for all tasks, then is unloaded
        for task in tasks:
            if time.time() > deadline or (root / "STOP").exists(): break
            if not a.fixture:
                ok, why = model_server(cfg, model, rep)
                if not ok: rep.ev("skipping %s: %s" % (model, why)); rep.r["runs"].append({"task": task["id"], "title": task["title"], "model": model, "branch": "-", "attempts": [], "result": "blocked: " + why}); continue
            try: attempt_task(cfg, root, repo, base, task, model, rep, ask_fn, deadline)
            except Exception as e: rep.ev("%s %s crashed: %r" % (task["id"], model, e)); rep.r["runs"].append({"task": task["id"], "title": task["title"], "model": model, "branch": "-", "attempts": [], "result": "error: %r" % e})
        if not a.fixture: unload(cfg, model)
    rep.r["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S"); rep.save(); print("MORNING REPORT", morning(rep, cfg, root))


if __name__ == "__main__": main()
