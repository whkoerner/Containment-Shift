"""Acceptance T001: importing opt_profiles must not leak an open file handle (ResourceWarning: unclosed file)."""
import pathlib, subprocess, sys
WF = pathlib.Path(__file__).resolve().parents[3] / "workforce2"
def test_import_leaves_no_unclosed_file():
    p = subprocess.run([sys.executable, "-X", "dev", "-W", "error::ResourceWarning", "-c", "import sys; sys.path.insert(0, %r); import opt_profiles; print(len(opt_profiles.P['categories']))" % str(WF)], capture_output=True, text=True)
    assert p.returncode == 0 and "ResourceWarning" not in p.stderr, p.stderr[-800:]
def test_profiles_still_resolve():
    sys.path.insert(0, str(WF)); import opt_profiles
    assert opt_profiles.resolve("CS-0010", "major_creature", "automatic")["lod_tris"][0] > 0
