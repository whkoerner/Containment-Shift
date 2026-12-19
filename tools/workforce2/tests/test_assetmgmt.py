import json, os, pathlib, sys, time
HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "app"))
import assetmgmt as am


def mk(tmp, cid, rev=1, **c):
    d = tmp / "production" / "Concepts" / cid / ("revision-%03d" % rev); d.mkdir(parents=True)
    (d / "concept.json").write_text(json.dumps(dict(id=cid, revision=rev, name=cid, **c)))
    (d / "a.png").write_bytes(b"x" * 1000); return d


def old(p, days):
    t = time.time() - days * 86400
    for r, ds, fs in os.walk(p):
        for n in ds + fs: os.utime(os.path.join(r, n), (t, t))
    os.utime(p, (t, t))


def mgr(tmp, ctx=None):
    ws = tmp / "production"; ws.mkdir(exist_ok=True)
    return am.Manager(ws, ws / "Concepts", ctx=lambda: ctx or {})


def test_classify():
    f = lambda **k: am.classify(**k)["class"]
    assert f(category="Creature (Hostile)") == "organic_creature"
    assert f(category="Humanoid character") == "humanoid"
    assert f(name="Wolf", description="a quadruped hunter") == "quadruped"
    assert f(category="Industrial machinery", name="Coolant pump") == "interactive_machinery"
    assert f(category="Modular wall") == "modular_architecture"
    assert f(name="Operational lab", description="a complete laboratory room") == "complete_room"
    assert f(name="Crate") == "static_prop"
    r = am.classify(description="A creature that transforms into a second form")
    assert r["class"] == "linked_transforming" and r["supported"] is False and "NOT SUPPORTED" in r["method"]
    assert am.classify()["source"].startswith("default")


def test_lifecycle_and_trash_restore(tmp_path):
    m = mgr(tmp_path); d = mk(tmp_path, "CS-0001"); cd = d.parent
    assert m.lifecycle(cd)["state"] is None
    m.set_lifecycle(cd, state="archived", favorite=True); lc = m.lifecycle(cd)
    assert lc["state"] == "archived" and lc["favorite"] and lc["history"]
    try: m.set_lifecycle(cd, state="bogus"); assert False
    except ValueError: pass
    pl = m.plan([{"path": str(cd), "concept_id": "CS-0001", "concept_dir": str(cd)}]); assert pl["items"][0]["allowed"] and pl["total_bytes"] >= 1000
    r = m.move_to_trash([{"path": str(cd), "concept_id": "CS-0001", "concept_dir": str(cd)}], "test")
    assert r[0]["done"] and not cd.exists() and len(m.list_trash()) == 1 and len(m.knowledge_list()) == 1
    out = m.restore(r[0]["trash_id"]); assert cd.exists() and (d / "a.png").exists() and not m.list_trash()
    assert m.knowledge_list()  # knowledge survives restore
    assert m.remove_knowledge("CS-0001") == 1 and not m.knowledge_list()


def test_dependency_protection(tmp_path):
    ctx = {"active_tasks": [{"id": 7, "concept_id": "CS-0002", "state": "running"}], "game_assets": ["CS-0003"]}
    m = mgr(tmp_path, ctx)
    a = mk(tmp_path, "CS-0002").parent; b = mk(tmp_path, "CS-0003").parent; c = mk(tmp_path, "CS-0004").parent
    m.set_lifecycle(c, protected=True)
    for p, cid in ((a, "CS-0002"), (b, "CS-0003"), (c, "CS-0004")):
        row = m.plan([{"path": str(p), "concept_id": cid, "concept_dir": str(p)}])["items"][0]
        assert not row["allowed"] and row["blockers"], cid
        res = m.move_to_trash([{"path": str(p), "concept_id": cid, "concept_dir": str(p)}], "t")
        assert not res[0]["done"] and p.exists()
    assert "active production job" in m.plan([{"path": str(a), "concept_id": "CS-0002"}])["items"][0]["blockers"][0].lower()


def test_reference_scan(tmp_path):
    scan = tmp_path / "jobs"; scan.mkdir(); (scan / "job.json").write_text(json.dumps({"uses": "CS-0009 kit"}))
    m = mgr(tmp_path, {"scan_dirs": [str(scan)]}); p = mk(tmp_path, "CS-0009").parent
    row = m.plan([{"path": str(p), "concept_id": "CS-0009"}])["items"][0]
    assert not row["allowed"] and "Referenced by" in row["blockers"][0]
    (scan / "job.json").write_text("{}"); assert m.plan([{"path": str(p), "concept_id": "CS-0009"}])["items"][0]["allowed"]


def test_never_touches_protected_or_outside(tmp_path):
    m = mgr(tmp_path); ws = tmp_path / "production"
    (ws / "tasks.db").write_text("db"); (ws / "Trash").mkdir(exist_ok=True); outside = tmp_path / "models"; outside.mkdir(); (outside / "w.safetensors").write_text("w")
    for p in (ws / "tasks.db", ws / "Trash", ws, ws / "Concepts", outside, outside / "w.safetensors"):
        pl = m.plan([{"path": str(p)}])["items"][0]; assert pl["error"] and not pl["allowed"], p


def test_retention_and_permanent_gate(tmp_path):
    m = mgr(tmp_path)
    rej = mk(tmp_path, "CS-0010"); (rej / "owner_decision.json").write_text(json.dumps({"decision": "rejected", "ts": time.strftime(am.STAMP, time.localtime(time.time() - 10 * 86400))}))
    fresh = mk(tmp_path, "CS-0011"); (fresh / "owner_decision.json").write_text(json.dumps({"decision": "rejected", "ts": time.strftime(am.STAMP)}))
    prac = mk(tmp_path, "CS-0012", disposable_test=True, source={"imported": time.strftime(am.STAMP, time.localtime(time.time() - 9 * 86400))})
    keep = mk(tmp_path, "CS-0013")
    r1 = mk(tmp_path, "CS-0014", 1); r2 = mk(tmp_path, "CS-0014", 2); old(r1, 40); old(r2, 40)
    tmpd = tmp_path / "production" / "tmp"; tmpd.mkdir(); (tmpd / "x.part").write_bytes(b"y" * 50); old(tmpd / "x.part", 2)
    pv = m.cleanup_preview(); pol = {(i["policy"], i["concept_id"]) for i in pv["items"]}
    assert ("rejected_concepts", "CS-0010") in pol and ("practice_assets", "CS-0012") in pol and ("superseded_revisions", "CS-0014") in pol and ("temp_files", None) in pol
    assert ("rejected_concepts", "CS-0011") not in pol and not any(i["concept_id"] == "CS-0013" for i in pv["items"])
    run = m.run_cleanup()
    assert len(run["moved_to_trash"]) >= 4 and not run["purged"]["deleted_items"] and not (rej.parent).exists() and keep.exists() and fresh.exists() and r2.exists() and not r1.exists()
    assert len(m.list_trash()) >= 4  # recoverable, nothing permanently deleted
    # trash aging: nothing is purged unless the owner enables permanent deletion
    for t in m.list_trash(): old(m.trash / t["id"], 40); mf = json.loads((m.trash / t["id"] / "manifest.json").read_text()); mf["epoch"] = time.time() - 40 * 86400; (m.trash / t["id"] / "manifest.json").write_text(json.dumps(mf))
    n0 = len(m.list_trash()); assert m.run_cleanup()["purged"]["deleted_items"] == 0 and len(m.list_trash()) == n0
    m.save_retention({"allow_permanent_delete": True}); assert m.run_cleanup()["purged"]["deleted_items"] == n0 and not m.list_trash()
    m.save_retention({"policies": {"trash": {"enabled": False}}}); assert m.retention()["policies"]["trash"]["enabled"] is False


def test_storage_and_lowdisk(tmp_path):
    m = mgr(tmp_path); mk(tmp_path, "CS-0020"); s = m.storage(); assert s["workforce_total"] >= 1000 and s["disk_free"] > 0 and s["disk_status"] in ("ok", "low", "blocked")
    m.save_retention({"low_disk_block_gb": 10 ** 9}); ok, why = m.can_start_production(); assert not ok and "paused" in why
    m.save_retention({"low_disk_block_gb": 0, "low_disk_warn_gb": 0}); assert m.can_start_production()[0]


def test_scheduled_cleanup_then_restore_and_dependencies(tmp_path):
    """Disposable workspace: aged practice + rejected concepts are cleaned up by retention; protected / active-task / game-asset concepts survive;
    cleanup goes to recoverable trash, permanent delete stays off, and everything restores intact."""
    ctx = {"active_tasks": [{"id": 3, "concept_id": "ACC-ACTIVE", "state": "running"}], "game_assets": ["ACC-GAME"]}
    m = mgr(tmp_path, ctx); ids = {}
    for cid, extra in (("ACC-OLD-PRACTICE", {"disposable_test": True}), ("ACC-PROT", {"disposable_test": True}), ("ACC-ACTIVE", {"disposable_test": True}),
                       ("ACC-GAME", {"disposable_test": True}), ("ACC-FRESH", {"disposable_test": True}), ("ACC-REAL", {})):
        d = mk(tmp_path, cid, **extra); ids[cid] = d.parent
        if cid != "ACC-FRESH": old(d.parent, 20)
    m.set_lifecycle(ids["ACC-PROT"], protected=True)
    run = m.run_cleanup()
    nm = lambda x: pathlib.Path(x["path"]).name; moved = {nm(x) for x in run["moved_to_trash"]}; skipped = {nm(x) for x in run["skipped"]}
    assert moved == {"ACC-OLD-PRACTICE"}, moved
    assert {"ACC-PROT", "ACC-ACTIVE", "ACC-GAME"} <= skipped
    for survivor in ("ACC-PROT", "ACC-ACTIVE", "ACC-GAME", "ACC-FRESH", "ACC-REAL"): assert ids[survivor].exists(), survivor
    assert not ids["ACC-OLD-PRACTICE"].exists() and run["permanent_delete_enabled"] is False and run["purged"]["deleted_items"] == 0
    assert len(m.list_trash()) == 1
    m.restore(m.list_trash()[0]["id"]); assert (ids["ACC-OLD-PRACTICE"] / "revision-001" / "a.png").exists() and not m.list_trash()
    assert m.run_cleanup()["moved_to_trash"]  # eligible again, still recoverable
    assert m.list_trash() and m.retention()["allow_permanent_delete"] is False
