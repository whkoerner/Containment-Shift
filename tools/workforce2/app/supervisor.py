"""Supervisor review packages (shared by the worker and Asset Studio). Pure stdlib.
<workspace>/supervisor/latest/            always the newest snapshot
<workspace>/supervisor/<YYYYmmdd-HHMM>/   persistent hourly packages, status in package.json:
    status: awaiting_supervisor_review | reviewed     (a reviewer adds review.md and sets status)
Claude reviews ONLY finished candidates, reference fidelity, recurring failures, validation, resources, systemic problems."""
import json, time, pathlib, collections


def _counts(rows):
    c = collections.Counter(r["state"] for r in rows); return dict(c)


def write_package(root, db, persistent, resources=None, reason="interval"):
    root = pathlib.Path(root); rows = db.all()
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    errs = collections.Counter(((r["error"] or "").split(":")[0][:80]) for r in rows if r["state"] in ("failed", "blocked") and r["error"])
    review = []
    ar = root / "awaiting_review"
    if ar.exists():
        for d in sorted(p for p in ar.iterdir() if p.is_dir()):
            rec = d / "asset_record.json"
            if not rec.exists(): continue
            try: r = json.loads(rec.read_text(encoding="utf-8"))
            except Exception: continue
            dec = {}
            try: dec = json.loads((d / "owner_review.json").read_text(encoding="utf-8"))
            except Exception: pass
            review.append({"dir": d.name, "concept_id": r.get("concept_id"), "revision": r.get("revision"), "method": r.get("method"),
                           "disposable": r.get("disposable", False), "candidates": len(r.get("candidates") or [1]),
                           "comparison": r.get("reference_comparison"), "owner_decisions": dec})
    lines = ["# Supervisor package (%s, %s)" % (now, reason), "",
             "Scope for the reviewer: finished candidates, reference fidelity, recurring failures, technical validation, resource issues, systemic modelling problems. "
             "Do NOT redo routine modelling; Ollama owns production and repairs.", "",
             "Task counts: %s" % json.dumps(_counts(rows)), "Resources: %s" % json.dumps(resources or {}), "",
             "## Recurring failure causes", ""] + (["- %dx %s" % (n, e) for e, n in errs.most_common(10)] or ["- none"]) + [
             "", "## Candidates awaiting review (see `awaiting_review/<dir>/`: renders, asset_record.json, validation.json, provenance)", ""] + (
             ["- %s (%s r%s, method %s, %d candidate(s)%s) automated comparison: %s" % (x["dir"], x["concept_id"], x["revision"], x["method"], x["candidates"],
               ", PRACTICE" if x["disposable"] else "", json.dumps(x["comparison"])[:200]) for x in review] or ["- none"]) + [
             "", "## All tasks", "", "| task | kind | concept | rev | state | repairs | error/result |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| %d | %s | %s | %s | %s | %s | %s |" % (r["id"], r.get("kind") or "produce", r["concept_id"], r["revision"], r["state"], r["repair_attempts"],
                                                         (r["error"] or r["result"] or "")[:160].replace("|", "/").replace("\n", " ")))
    lines += ["", "Reviewer: write `review.md` in this folder (deficiencies, recommendations per candidate) and set package.json status to `reviewed`."]
    targets = [root / "supervisor" / "latest"]
    if persistent: targets.append(root / "supervisor" / time.strftime("%Y%m%d-%H%M"))
    for d in targets:
        d.mkdir(parents=True, exist_ok=True)
        (d / "summary.md").write_text("\n".join(lines), encoding="utf-8")
        (d / "tasks.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
        meta = d / "package.json"
        if d.name == "latest" or not meta.exists():
            meta.write_text(json.dumps({"created": now, "reason": reason, "status": "awaiting_supervisor_review", "review_items": review}, indent=1), encoding="utf-8")
    return str(targets[-1])


def list_packages(root):
    sd = pathlib.Path(root) / "supervisor"; out = []
    if not sd.exists(): return out
    for d in sorted((p for p in sd.iterdir() if p.is_dir() and p.name != "latest"), reverse=True):
        try: m = json.loads((d / "package.json").read_text(encoding="utf-8"))
        except Exception: m = {}
        out.append({"name": d.name, "created": m.get("created"), "status": m.get("status", "unknown"), "items": len(m.get("review_items") or []),
                    "has_review": (d / "review.md").exists()})
    return out
