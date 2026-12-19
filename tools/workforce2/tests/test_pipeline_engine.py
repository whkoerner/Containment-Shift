"""Component tests of the staged engine logic (sandbox): brief interpretation, checkpoint resume, strategy retries, critical gate. Stage tools are faked; this does NOT test Blender/TRELLIS."""
import json, pathlib, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "app")); sys.path.insert(0, str(ROOT))
import pipeline


def mk(brief="2.5 m tall creature with arms and legs, humanoid", images=()):
    d = pathlib.Path(tempfile.mkdtemp()); return pipeline.submit(d, brief, images)


def test_interpretation_needs_no_manual_fields():
    assert pipeline.interpret_brief("thin humanoid creature with long arms")["rig_template"] == "humanoid"
    assert pipeline.interpret_brief("a concrete wall module")["rig_template"] is None
    assert pipeline.interpret_brief("modular laboratory room")["workflow"] == "environment"


def test_resume_skips_done_and_retries_with_new_strategy(monkeypatch):
    jd = mk(); calls = []
    def fake(job, cfg, s):
        calls.append((s["name"], s["attempts"], dict(s.get("strategy_opts", {}))))
        if s["name"] == "concept": s["outputs"] = {"reference": "x.png"}
        elif s["name"] == "generate3d": s["outputs"] = {"raw_glb": "x.glb"}
        elif s["name"] == "refine":
            if s["attempts"] < 2: raise RuntimeError("non-manifold")
            s["outputs"] = {"dir": "d", "non_manifold_edges_lod0": 0, "lod_tris": [1]}
        elif s["name"] == "rig": s["outputs"] = {"ok": False, "deformation": {"failed": ["shoulder_raise_90_L"]}, "clips": {"failed": []}}
        else: s["outputs"] = {}
    monkeypatch.setattr(pipeline, "run_stage", fake)
    j = pipeline.run(jd, {}); assert j.j["state"] == "completed"
    assert [c for c in calls if c[0] == "refine"][1][2] == {"surface_smooth": 2}   # second attempt used a different strategy
    v = j.j["verdict"]; assert v["gameplay_ready"] is False and "shoulder_raise_90_L" in " ".join(v["blockers"])   # critical failure blocks approval
    n = len(calls); pipeline.run(jd, {}); assert len(calls) == n                      # resume: completed stages are not re-run


def test_failed_stage_stops_job_and_keeps_completed_stages(monkeypatch):
    jd = mk()
    def fake(job, cfg, s):
        if s["name"] == "generate3d": raise RuntimeError("TRELLIS down")
        s["outputs"] = {"reference": "x"}
    monkeypatch.setattr(pipeline, "run_stage", fake); j = pipeline.run(jd, {})
    assert j.j["state"] == "failed" and j.stage("concept")["status"] == "done" and j.stage("generate3d")["status"] == "failed"
    assert j.j["verdict"]["gameplay_ready"] is False


def test_concept_scoring_rejects_skeleton_unless_requested():
    ok = {"matches_brief": 4, "skeleton_or_exposed_bones": False, "single_full_body_figure": True, "rig_friendly_pose": True, "violates_brief_prohibitions": False, "problems": []}
    skel = dict(ok, skeleton_or_exposed_bones=True)
    assert pipeline.score_concept(ok, "thin creature")[0] == 5
    assert pipeline.score_concept(skel, "thin creature with smooth face")[0] == 0
    assert pipeline.score_concept(skel, "an undead skeleton warrior")[0] > 0
    assert pipeline.score_concept(dict(ok, single_full_body_figure=False), "x")[0] == 0


def test_select_concept_picks_best_and_raises_when_none_acceptable(tmp_path):
    jd = mk(); job = pipeline.Job(jd); imgs = ["a.png", "b.png", "c.png"]
    res = {"a.png": {"matches_brief": 2, "skeleton_or_exposed_bones": True, "single_full_body_figure": True, "rig_friendly_pose": True, "problems": []},
           "b.png": {"matches_brief": 4, "skeleton_or_exposed_bones": False, "single_full_body_figure": True, "rig_friendly_pose": False, "problems": []},
           "c.png": {"matches_brief": 3, "skeleton_or_exposed_bones": False, "single_full_body_figure": True, "rig_friendly_pose": True, "problems": []}}
    import types; pipeline.gpusched = types.SimpleNamespace(unload_ollama=lambda *a, **k: None); sys.modules["gpusched"] = pipeline.gpusched
    out = pipeline.select_concept(job, {"ollama_url": "x"}, imgs, judge=lambda i: res[i]); assert out["reference"].endswith("c.png") or out["reference"].endswith("b.png"); assert out["chosen_score"] == 4
    import pytest
    with pytest.raises(RuntimeError): pipeline.select_concept(job, {"ollama_url": "x"}, ["a.png"], judge=lambda i: res["a.png"])


def test_prohibitions_in_brief_are_rejected_and_become_negatives():
    ok = {"matches_brief": 4, "skeleton_or_exposed_bones": False, "single_full_body_figure": True, "rig_friendly_pose": True, "violates_brief_prohibitions": False, "problems": []}
    assert pipeline.score_concept(dict(ok, violates_brief_prohibitions=True, problems=["horns"]), "no horns")[0] == 0
    assert pipeline.score_concept(dict(ok, matches_brief=2), "x")[0] == 0
    neg = pipeline.extract_negatives("A thin creature. No spikes, horns, fangs, claws or blood. Standing pose.")
    assert {"spikes", "horns", "fangs", "claws", "blood"} <= set(neg)


def test_pose_failure_repairs_upstream_then_succeeds(monkeypatch):
    jd = mk(); seen = {"rig": 0, "salts": []}
    def fake(job, cfg, s):
        n = s["name"]
        if n == "concept": seen["salts"].append((s.get("strategy_opts") or {}).get("seed_salt")); s["outputs"] = {"reference": "x.png"}
        elif n == "generate3d": s["outputs"] = {"raw_glb": "x.glb"}
        elif n == "refine": s["outputs"] = {"dir": "d", "non_manifold_edges_lod0": 0, "lod_tris": [1]}
        elif n == "rig":
            seen["rig"] += 1
            if seen["rig"] == 1: raise RuntimeError("PoseNotRigFriendly: arm L not found")
            s["outputs"] = {"ok": True, "deformation": {"failed": []}, "clips": {"failed": []}}
    monkeypatch.setattr(pipeline, "run_stage", fake); j = pipeline.run(jd, {})
    assert j.j["state"] == "completed" and seen["rig"] == 2 and seen["salts"] == [None, "u1"] and j.j["verdict"]["gameplay_ready"] is True


def test_pose_failure_is_bounded(monkeypatch):
    jd = mk()
    def fake(job, cfg, s):
        if s["name"] == "rig": raise RuntimeError("PoseNotRigFriendly: arm L not found")
        s["outputs"] = {"reference": "x", "raw_glb": "x", "dir": "d", "non_manifold_edges_lod0": 0, "lod_tris": [1]}
    monkeypatch.setattr(pipeline, "run_stage", fake); j = pipeline.run(jd, {})
    assert j.j["state"] == "failed" and j.j["upstream_resets"] == 2 and j.j["verdict"]["gameplay_ready"] is False


def test_reprocess_reuses_source_and_never_regenerates(monkeypatch, tmp_path):
    src = tmp_path / "gen.glb"; src.write_bytes(b"glTF")
    d = pipeline.submit_reprocess(tmp_path, src, "reprocess a fluffy cat creature", overrides={"category": "major_creature", "asset_id": "CS-0010"})
    calls = []
    def fake(job, cfg, s):
        calls.append(s["name"])
        if s["name"] == "refine":
            assert job.stage("generate3d")["outputs"]["raw_glb"] == str(src)
            s["outputs"] = {"dir": "d", "non_manifold_edges_lod0": 0, "lod_tris": [1], "defects": [{"kind": "uv_coverage_low", "lod": "LOD1", "meaning": "m"}]}
        else: s["outputs"] = {}
    monkeypatch.setattr(pipeline, "run_stage", fake)
    j = pipeline.run(d, {})
    assert "concept" not in calls and "generate3d" not in calls and "refine" in calls   # expensive stages reused, not re-run
    assert j.j["reprocess_of"]["source_glb"] == str(src)
    v = j.j["verdict"]; assert not v["technical_qa_passed"] and any("uv_coverage_low" in b for b in v["blockers"])


def test_reprocess_rejects_missing_or_non_glb(tmp_path):
    import pytest
    with pytest.raises(ValueError): pipeline.submit_reprocess(tmp_path, tmp_path / "nope.glb", "x" * 20)
    bad = tmp_path / "a.obj"; bad.write_text("v 0 0 0")
    with pytest.raises(ValueError): pipeline.submit_reprocess(tmp_path, bad, "x" * 20)


def test_gate_blocks_stalled_decimation_and_low_uv_but_only_notes_noisy_shading():
    class J: pass
    j = J(); j.j = {"interpretation": {}, "stages": [{"name": "refine", "status": "done", "outputs": {"dir": "d", "non_manifold_edges_lod0": 0, "defects": [
        {"kind": "decimation_stalled", "lod": "LOD0", "meaning": "a"}, {"kind": "uv_coverage_low", "lod": "LOD1", "meaning": "b"}, {"kind": "noisy_surface_shading", "lod": "LOD2", "action": "c"}]}}, {"name": "gate", "status": "pending"}]}
    pipeline.gate(j); v = j.j["verdict"]
    assert not v["technical_qa_passed"]
    assert sum("decimation_stalled" in b for b in v["blockers"]) == 1 and sum("uv_coverage_low" in b for b in v["blockers"]) == 1
    assert not any("noisy_surface_shading" in b for b in v["blockers"]) and any("noisy_surface_shading" in n for n in v["notes"])
