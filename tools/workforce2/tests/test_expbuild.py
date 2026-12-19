import json, pathlib, sys, tempfile, pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
import expbuild as eb
SHA = "ab12cd34" * 5

def mk(tmp, name="field-x", sha=SHA, branch=eb.BRANCH, kind="experimental", result="built", st_sha=None, exe=True):
    b = tmp / "Builds" / ("20261218-1750-%s-%s-%s" % (sha[:7], name, kind)); b.mkdir(parents=True)
    (b / "build.json").write_text(json.dumps({"commit": sha, "branch": branch, "kind": kind, "built": "t"}))
    if exe: (b / "ContainmentShift.exe").write_bytes(b"x")
    s = tmp / "st"; s.mkdir(exist_ok=True); (s / ("%s-status.json" % name)).write_text(json.dumps({"result": result, "commit": st_sha or sha}))
    return tmp / "Builds", s, b.name

def test_build_args_have_no_playground_overlay_and_fixed_branch():
    a = eb.build_args("Unity-Build.ps1", "field-1"); assert "-Playground" not in a and a[a.index("-Branch") + 1] == "astra/field-shift" and a[a.index("-Method") + 1] == "FieldShiftBuild.Windows" and a[a.index("-Kind") + 1] == "experimental"
    assert eb.new_name() != eb.new_name() and eb.new_name().startswith("field-")

def test_launch_ok_and_expected_sha(tmp_path):
    br, st, d = mk(tmp_path); exe, sha = eb.check_launch(br, st, d, SHA); assert exe.name == "ContainmentShift.exe" and sha == SHA
    assert eb.list_builds(br, st)[0]["launchable"] is True

@pytest.mark.parametrize("kw,msg", [({"result": "failed"}, "status record"), ({"st_sha": "f" * 40}, "status record"), ({"branch": "main"}, "not an experimental"), ({"kind": "stable"}, "not an experimental"), ({"exe": False}, "missing")])
def test_launch_refused(tmp_path, kw, msg):
    br, st, d = mk(tmp_path, **kw)
    with pytest.raises(ValueError, match=msg): eb.check_launch(br, st, d)

def test_wrong_sha_and_path_traversal_and_short_sha(tmp_path):
    br, st, d = mk(tmp_path)
    with pytest.raises(ValueError, match="expected SHA"): eb.check_launch(br, st, d, "0" * 40)
    for bad in ("../x", "a/b", ".."):
        with pytest.raises(ValueError): eb.check_launch(br, st, bad)
    br2, st2, d2 = mk(tmp_path / "t2", sha="abc1234")
    with pytest.raises(ValueError, match="40-character"): eb.check_launch(br2, st2, d2)
