"""Automated UI screenshots with Edge's own headless mode (no human click, no computer-use). Tries flag variants; records which worked.
usage: python uishot.py [tab ...]   -> reports/screenshots/studio_<tab>.png and reports/uishot.json"""
import json, os, pathlib, subprocess, sys, time, shutil, tempfile
WF = pathlib.Path(__file__).resolve().parent.parent
EDGE = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p)), None)
VARIANTS = [("new+timeout", ["--headless=new", "--timeout=20000"]), ("new+budget", ["--headless=new", "--virtual-time-budget=8000"]), ("old+budget", ["--headless=old", "--virtual-time-budget=8000"]), ("legacy", ["--headless", "--timeout=20000"])]
def shot(tab, f, name, flags, tmo=90):
    prof = tempfile.mkdtemp(prefix="cs-edge-"); f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists(): f.unlink()
    cmd = [EDGE] + flags + ["--disable-gpu", "--no-first-run", "--no-default-browser-check", "--user-data-dir=" + prof, "--window-size=1500,1000", "--screenshot=" + str(f), "http://127.0.0.1:8765/#" + tab + "&shot"]
    t = time.time(); p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try: p.wait(tmo); status = "exited rc=%s" % p.returncode
    except subprocess.TimeoutExpired:
        status = "timeout"; subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)  # only the process this script started
    shutil.rmtree(prof, ignore_errors=True)
    return {"variant": name, "status": status, "seconds": round(time.time() - t, 1), "png_bytes": f.stat().st_size if f.exists() else None}
if __name__ == "__main__":
    tabs = sys.argv[1:] or ["mon", "prod", "import"]; R = {"edge": EDGE, "tabs": {}, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}; good = None
    for tab in tabs:
        f = WF / "reports" / "screenshots" / ("studio_%s.png" % tab); tried = []
        for name, flags in ([v for v in VARIANTS if v[0] == good] if good else VARIANTS):
            r = shot(tab, f, name, flags); tried.append(r)
            if r["png_bytes"]: good = name; break
        R["tabs"][tab] = tried
    R["working_variant"] = good; (WF / "reports" / "uishot.json").write_text(json.dumps(R, indent=1)); print(json.dumps(R, indent=1))
