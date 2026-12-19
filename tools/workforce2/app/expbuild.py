"""Experimental game builds from Astra's field-shift branch (Studio's own isolated clone builds it; Astra's worktrees/branches are never touched).
Explicit opt-in only: the stable build and 'Play latest game' are unchanged. Launching requires a full-SHA check against the build record."""
import json, pathlib, re, secrets, time

BRANCH = "astra/field-shift"
METHOD = "FieldShiftBuild.Windows"
KIND = "experimental"
SHA40 = re.compile(r"^[0-9a-f]{40}$")


def new_name():
    return "field-%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), secrets.token_hex(2))


def build_args(ps1, name):
    """Unity-Build.ps1 arguments: no -Playground overlay, fixed branch/method/kind."""
    return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(ps1), "-Name", name, "-Branch", BRANCH, "-Method", METHOD, "-Kind", KIND, "-Inner"]


def _build_name(dirname):
    p = dirname.split("-")  # {yyyymmdd}-{hhmm}-{sha7}-{Name...}-{kind}
    return "-".join(p[3:-1]) if len(p) >= 5 else None


def _load(p):
    try: return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))
    except Exception: return {}


def check_launch(builds_root, status_dir, dirname, expected_sha=None):
    """Return (exe_path, full_sha) only if every check passes; otherwise raise ValueError saying which check failed."""
    if not dirname or dirname != pathlib.Path(dirname).name or dirname in (".", ".."): raise ValueError("build folder must be a plain folder name")
    d = pathlib.Path(builds_root) / dirname
    if not d.is_dir(): raise ValueError("no such build: %s" % dirname)
    m = _load(d / "build.json")
    if m.get("kind") != KIND or m.get("branch") != BRANCH: raise ValueError("not an experimental %s build (kind=%s branch=%s)" % (BRANCH, m.get("kind"), m.get("branch")))
    sha = m.get("commit") or ""
    if not SHA40.match(sha): raise ValueError("build record has no full 40-character commit SHA")
    if not dirname.split("-")[2:3] or not sha.startswith(dirname.split("-")[2]): raise ValueError("folder name does not match the recorded commit")
    nm = _build_name(dirname); st = _load(pathlib.Path(status_dir) / ("%s-status.json" % nm)) if nm else {}
    if st.get("result") != "built" or st.get("commit") != sha: raise ValueError("the build's status record does not confirm this commit (result=%s)" % st.get("result"))
    if expected_sha is not None and expected_sha != sha: raise ValueError("expected SHA %s but this build is %s" % (expected_sha, sha))
    exe = d / "ContainmentShift.exe"
    if not exe.exists(): raise ValueError("ContainmentShift.exe is missing from this build")
    return exe, sha


def list_builds(builds_root, status_dir):
    out = []; br = pathlib.Path(builds_root)
    for d in sorted((p for p in br.glob("*-field-*-%s" % KIND) if p.is_dir()), reverse=True) if br.exists() else []:
        m = _load(d / "build.json")
        try: exe, sha = check_launch(br, status_dir, d.name); ok, why = True, ""
        except ValueError as e: sha, ok, why = m.get("commit"), False, str(e)
        out.append({"dir": d.name, "commit": sha, "built": m.get("built"), "launchable": ok, "reason": why})
    return out
