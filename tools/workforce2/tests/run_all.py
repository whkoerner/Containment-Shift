"""Runs every test module in its OWN process (several modules start a Studio server / patch module globals and env at import; one shared process makes them interfere:
test_studio_sandbox passes 7/7 alone but fails when discovered together with other modules). Exit code != 0 if any module fails."""
import pathlib, subprocess, sys
H = pathlib.Path(__file__).resolve().parent; bad = []
for f in sorted(H.glob("test_*.py")):
    r = subprocess.run([sys.executable, "-m", "unittest", "tests." + f.stem], cwd=str(H.parent), capture_output=True, text=True); tail = (r.stderr.strip().splitlines() or ["?"])[-1]
    if "NO TESTS RAN" in tail: r = subprocess.run([sys.executable, str(f)], cwd=str(H.parent), capture_output=True, text=True); tail = "script-style: exit %d" % r.returncode   # assert-style modules run as scripts
    print("%-34s %s  %s" % (f.name, "PASS" if r.returncode == 0 else "FAIL", tail)); bad += [f.name] if r.returncode else []
print("FAILED modules:", bad or "none"); sys.exit(1 if bad else 0)
