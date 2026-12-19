"""Regression tests for Astra's review of 0f47317 (disposable fixtures only; sandbox component tests, not Windows production)."""
import json, pathlib, sys, tempfile, threading
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "app")); sys.path.insert(0, str(ROOT))
import pipeline, wfdb


def jobdir(brief="modular laboratory corridor room"):
    return pipeline.submit(pathlib.Path(tempfile.mkdtemp()), brief)


def test_crash_at_final_attempt_blocks_advance(monkeypatch):
    jd = jobdir(); j = json.loads((jd / "job.json").read_text()); names = [s["name"] for s in j["stages"]]
    assert "room_qa" in names and names[-1] == "gate"
    for s in j["stages"]:
        if s["name"] not in ("room_qa", "gate"): s["status"] = "done"; s["attempts"] = 1; s["outputs"] = {"kit_pass": True, "variants": {}, "ok": True, "deformation": {"failed": []}, "clips": {"failed": []}, "non_manifold_edges_lod0": 0}
        if s["name"] == "room_qa": s["status"] = "running"; s["attempts"] = pipeline.MAX_TRIES   # crash during the final attempt
    (jd / "job.json").write_text(json.dumps(j))
    monkeypatch.setattr(pipeline, "run_stage", lambda *a: (_ for _ in ()).throw(AssertionError("must not re-run beyond MAX_TRIES")))
    out = pipeline.run(jd, {}); v = out.j["verdict"]
    assert out.j["state"] == "failed" and v["technical_qa_passed"] is False and v["gameplay_ready"] is False and any("room_qa" in b for b in v["blockers"])


def test_gate_blocks_incomplete_and_evidence_free_stages():
    jd = jobdir(); job = pipeline.Job(jd)
    for s in job.j["stages"]:
        if s["name"] != "gate": s["status"] = "done"; s["outputs"] = {}
    job.stage(job.j["stages"][-2]["name"])["status"] = "running"; pipeline.gate(job)
    assert not job.j["verdict"]["technical_qa_passed"] and any("incomplete" in b for b in job.j["verdict"]["blockers"])
    assert job.j["verdict"]["owner_approval"] == "not given"
    job2 = pipeline.Job(jobdir()); 
    for s in job2.j["stages"]:
        if s["name"] != "gate": s["status"] = "done"
    pipeline.gate(job2); assert any("evidence" in b for b in job2.j["verdict"]["blockers"])


def test_resume_reruns_done_stage_without_evidence(monkeypatch):
    jd = jobdir(); j = json.loads((jd / "job.json").read_text()); ran = []
    for s in j["stages"]:
        if s["name"] != "gate": s["status"] = "done"; s["outputs"] = {"x": 1, "kit_pass": True, "variants": {}, "deformation": {"failed": []}, "clips": {"failed": []}, "non_manifold_edges_lod0": 0}
    nm = next(s for s in j["stages"] if s["name"] == "room_qa"); nm.pop("outputs")
    (jd / "job.json").write_text(json.dumps(j))
    def fake(job, cfg, s): ran.append(s["name"]); s["outputs"] = {"kit_pass": True, "variants": {}}
    monkeypatch.setattr(pipeline, "run_stage", fake); out = pipeline.run(jd, {})
    assert ran == ["room_qa"] and out.j["state"] == "completed" and out.j["verdict"]["technical_qa_passed"]


def test_unique_job_ids_in_the_same_second():
    ws = pathlib.Path(tempfile.mkdtemp()); ids = {pipeline.submit(ws, "a wall module").name for _ in range(25)}
    assert len(ids) == 25


def _add(db, n):
    for i in range(n): db.add("rev%d" % i, "C%d" % i, 1, "h%d" % i)


def test_two_connections_never_claim_the_same_task_and_recover_spares_foreign_lease():
    path = pathlib.Path(tempfile.mkdtemp()) / "tasks.db"; a = wfdb.DB(str(path)); b = wfdb.DB(str(path)); _add(a, 60)
    got = {"a": [], "b": []}
    def work(name, _):
        db = wfdb.DB(str(path))   # each thread owns its connection, like separate workers
        while True:
            t = db.claim_next()
            if not t: break
            got[name].append(t["id"])
    ts = [threading.Thread(target=work, args=("a", None)), threading.Thread(target=work, args=("b", None))]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert len(got["a"]) + len(got["b"]) == 60 and not set(got["a"]) & set(got["b"])
    c = wfdb.DB(str(path)); a2 = wfdb.DB(str(path)); a2.c.execute("UPDATE tasks SET state='pending', lease_owner=NULL"); a2.c.commit()
    t = a.claim_next(); assert t and a.get(t["id"])["state"] == "running"
    assert b.recover() == 0 and a.get(t["id"])["state"] == "running"          # another connection's recover must not requeue a live lease
    assert b.recover(alive=lambda pid: False) == 1 and a.get(t["id"])["state"] == "pending"   # a dead owner's task is requeued
    assert a.claim(t["id"]) is True and b.claim(t["id"]) is False
