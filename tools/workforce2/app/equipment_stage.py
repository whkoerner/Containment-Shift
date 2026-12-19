"""Studio production stage for functional equipment, mechanical/infrastructure parts and environments (deterministic trusted generators; no model-generated code).
Worker hook: process_produce -> if equipment_stage.handles(c): equipment_stage.produce(...). Output lands in awaiting_review/<id>_rNNN in the SAME record shape the existing
library/approval UI reads. Fail-closed: a candidate is `valid` only when the generator's own QA passed; nothing is ever approved here (maturity: integrated into the
production engine; NOT visually reviewed, NOT Unity-validated)."""
import json, pathlib, re, shutil, time, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
HERE = pathlib.Path(__file__).resolve().parent.parent
FAMILY_WORDS = [("pumping station", "environment_station"), ("pump station", "environment_station"), ("flashlight", "flashlight"), ("torch", "flashlight"), ("wrench", "wrench"), ("spanner", "wrench"),
                ("valve", "valve"), ("elbow", "pipe_elbow"), ("t-junction", "pipe_tee"), ("tee", "pipe_tee"), ("reducer", "pipe_reducer"), ("pipe support", "pipe_support"), ("support", "pipe_support"),
                ("gauge", "gauge"), ("pump", "pump"), ("pipe", "pipe_straight")]
SUPPORTED_FEATURES = {"flashlight": ["rechargeable", "battery", "switch", "lens", "grip", "rugged", "emissive"], "wrench": ["24 mm", "repair", "grip", "box end", "open end"], "valve": ["rotating", "handle", "handwheel", "socket"],
                      "gauge": ["pressure", "needle", "bar"], "pump": ["inlet", "outlet", "motor"], "environment_station": ["multi-level", "stairs", "catwalk", "railings", "pumps", "pipes", "valves"]}
EXPERIMENTAL = ["animation", "audio", "operating state", "glass", "fluid"]
def _num(rx, text, cast=float):
    m = re.search(rx, text, re.I); return cast(m.group(1)) if m else None
def interpret(c):
    text = ("%s. %s. %s" % (c.get("name", ""), c.get("category", ""), c.get("_description", ""))).lower(); fam = None
    for w, f in FAMILY_WORDS:
        if re.search(r"\b" + re.escape(w) + r"\b", text): fam = f; break
    if fam is None: return None
    p = {}
    dn = _num(r"dn\s?(\d{2,3})", text, int); mm = _num(r"(\d{1,3})\s?mm", text); bar = _num(r"(\d{1,3})\s?bar", text); lm = _num(r"(\d{2,4})\s?lumens?", text)
    if fam == "wrench" and mm: p["jaw_opening"] = mm / 1000.0
    if fam in ("valve", "pipe_straight", "pipe_elbow", "pipe_tee", "pipe_support", "pump") and dn: p["dn"] = dn
    if fam == "pipe_reducer" and dn: p["dn"] = dn
    if fam == "gauge" and bar: p["max_bar"] = bar
    if fam == "flashlight" and lm: p["lumens"] = lm
    if fam == "flashlight" and "rugged" in text: p["wear"] = 0.4
    p = dict(DEFAULTS.get(fam, {}), **p)
    feats = []
    for w in SUPPORTED_FEATURES.get(fam, []):
        if re.search(r"\b" + re.escape(w), text): feats.append({"feature": w, "status": "supported"})
    for w in EXPERIMENTAL:
        if w in text: feats.append({"feature": w, "status": "experimental/not generated" if w != "glass" else "unsupported"})
    return {"family": fam, "params": p, "features": feats, "category_route": "environment" if fam.startswith("environment") else "equipment/mechanical (no creature rigging, no image-to-3D)",
            "estimated_seconds": 90 if fam.startswith("environment") else 25}
DEFAULTS = {"flashlight": {"body_length": 0.22, "body_radius": 0.03, "head_radius": 0.045, "head_length": 0.07, "grip_rings": 6, "switch_frac": 0.3, "cells": 3, "lumens": 900, "beam_angle_deg": 35, "wear": 0.3}, "wrench": {"length": 0.3, "jaw_opening": 0.024, "thickness": 0.01, "handle_width": 0.022, "wear": 0.4}, "valve": {"dn": 100, "turns": 6, "wheel_radius": 0.14, "wear": 0.2}, "pipe_straight": {"dn": 100, "length": 1.5}, "pipe_elbow": {"dn": 100, "angle_deg": 90, "bend_mult": 1.5}, "pipe_tee": {"dn": 100, "run_length": 1.0, "branch_length": 0.6}, "pipe_reducer": {"dn": 150, "dn_small": 100, "length": 0.5}, "pipe_support": {"dn": 100, "height": 0.6}, "gauge": {"dial_diameter": 0.1, "max_bar": 16}, "pump": {"dn": 100, "dn_out": 80, "base_length": 1.0}}
EQUIP_CATEGORIES = {"equipment", "tool", "handheld", "handheld_tool", "mechanical", "mechanical_equipment", "infrastructure", "industrial_infrastructure", "environment", "environment_module"}
def handles(c):
    """explicit opt-in only (category or engine); legacy parametric concepts keep their existing route."""
    return ((c.get("engine") == "equipment") or str(c.get("category", "")).lower().replace(" ", "_") in EQUIP_CATEGORIES) and interpret(c) is not None
def _gen(cfg, family, params, tag, d, run_blender):
    spec = d / "spec.json"
    if family == "environment_station":
        seed = int(params.get("seed", 1)); rc, tail = run_blender(cfg, HERE / "blender" / "station.py", [seed, d], 600); return rc, tail, d / "CS-R0002.environment.json"
    json.dump({"family": family, "tag": tag, "params": params}, open(spec, "w")); rc, tail = run_blender(cfg, HERE / "blender" / "equipment.py", [spec, d], 600); return rc, tail, d / (tag + ".equipment.json")
def build_record(c, family, req, d, man_path, rc, tail, t_start, rev_dir, reason, dest):
    ok = False; failures = []; man = {}
    try:
        man = json.load(open(man_path)); qa = man.get("qa") or {}
        if "layout_validation" in man: ok = man["layout_validation"]["pass"]; failures = [x["name"] for x in man["layout_validation"]["checks"] if not x["pass"]]
        else: ok = qa.get("pass") is True; failures = [x["name"] for x in qa.get("checks", []) if not x["pass"]]
        if not ok and not failures: failures = ["generator rejected the spec or produced no QA: " + tail[-300:]]
    except Exception as e: failures = ["no manifest: %r %s" % (e, tail[-300:])]
    previews = sorted(p.name for p in d.glob("*.png")); stem = man_path.name.split(".")[0]
    cand = {"name": "candidate_1", "dir": "candidate_1", "valid": bool(ok), "failures": failures, "dims_m": man.get("dims_m"), "tris": man.get("tris") or man.get("tris_est"), "previews": previews,
            "fbx": stem + ".fbx", "blend": stem + ".blend", "glb": stem + ".glb", "seconds": round(time.time() - t_start, 1), "provenance": "provenance.json", "manifest": man_path.name}
    return {"concept_id": c["id"], "name": c.get("name"), "revision": c["revision"], "content_hash": c["_hash"], "approval": reason, "disposable": c.get("disposable_test") is True, "method": "P-equipment",
            "family": family, "interpreted_requirements": req, "candidates": [cand], "production_seconds": cand["seconds"], "repair_history": [], "rigging": "none: rigid/articulated equipment (creature rigging bypassed)",
            "maturity": {"level": "4 integrated into Studio production engine", "geometry_qa": bool(ok), "visually_reviewed": False, "unity_validated": False, "production_ready": False},
            "provenance": {"method": "deterministic trusted generator (blender/%s)" % ("station.py" if family.startswith("environment") else "equipment.py"), "third_party_assets": [], "license": "original/generated"},
            "reference_images": c.get("_images", []), "rev_dir": rev_dir, "note": "Geometry/layout QA only. Awaiting owner review; NOT accepted for Unity."}
def generate(cfg, c, req, gd, run_blender, reason, rev_dir, extra_params=None):
    """SHARED stage implementation (worker queue AND Studio job pipeline call this): generate with the trusted generator, run its QA, return the asset record. Never approves."""
    t0 = time.time(); gd = pathlib.Path(gd); gd.mkdir(parents=True, exist_ok=True); tag = re.sub(r"[^A-Za-z0-9_.-]", "_", c["id"]); params = dict(req["params"]); params.update(extra_params or {})
    rc, tail, man = _gen(cfg, req["family"], params, tag, gd, run_blender)
    rec = build_record(c, req["family"], req, gd, man, rc, tail, t0, rev_dir, reason, None); rec["params_used"] = params; return rec
def register(workspace, rec, gen_dir):
    """SHARED library registration: awaiting_review/<id>_r<rev>. Callers must only register records whose candidate is valid (fail closed)."""
    if not rec["candidates"][0]["valid"]: raise RuntimeError("refusing to register an asset whose QA failed: %s" % rec["candidates"][0]["failures"][:5])
    dest = pathlib.Path(workspace) / "awaiting_review" / ("%s_r%03d" % (rec["concept_id"], rec["revision"]))
    if dest.exists(): shutil.rmtree(dest)
    dest.mkdir(parents=True); shutil.copytree(gen_dir, dest / "candidate_1"); json.dump(rec, open(dest / "asset_record.json", "w"), indent=1); return dest
def produce(w, t, c, out, reason, t_start):
    """called from Worker.process_produce; returns after setting the task state."""
    import worker as W
    tid, cid = t["id"], c["id"]; req = interpret(c)
    w.stage(tid, cid, "interpreting requirements", requirements=req); w.stage(tid, cid, "generating (%s)" % req["family"])
    gd = out / "candidate_1"; rec = generate(w.cfg, c, req, gd, W.run_blender, reason, t["rev_dir"])
    if rec["candidates"][0]["valid"]:
        dest = register(w.root, rec, gd); w.db.set(tid, "awaiting_review", result={"dir": str(dest)}, error=None); w.stage(tid, cid, "awaiting review", dir=str(dest))
    else: w.db.set(tid, "failed", error="generator QA failed: %s" % rec["candidates"][0]["failures"][:5]); w.log("task %d equipment QA failed: %s" % (tid, rec["candidates"][0]["failures"][:5]))
def register_existing(root, prod_dir):
    """Register already-generated queue outputs (production/equipment/<run>/equipment/<id>/) as awaiting_review entries WITHOUT regenerating."""
    root, prod = pathlib.Path(root), pathlib.Path(prod_dir); n = 0
    for d in sorted((prod / "equipment").iterdir()) if (prod / "equipment").exists() else []:
        mp = d / (d.name + ".equipment.json")
        if not mp.exists(): continue
        man = json.load(open(mp)); c = {"id": d.name, "revision": 1, "name": d.name, "_hash": "imported-" + d.name, "_images": []}
        dest = root / "awaiting_review" / ("%s_r001" % d.name)
        if dest.exists(): continue
        rec = build_record(c, man["family"], {"family": man["family"], "imported": True}, d, mp, 0, "", time.time(), str(d), "imported from queue run", dest)
        rec["candidates"][0]["seconds"] = 0; shutil.copytree(d, dest / "candidate_1"); json.dump(rec, open(dest / "asset_record.json", "w"), indent=1); n += 1
    return n
if __name__ == "__main__":
    print("registered", register_existing(sys.argv[1], sys.argv[2]))
