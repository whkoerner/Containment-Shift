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
