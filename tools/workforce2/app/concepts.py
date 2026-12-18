"""Concept import + approval verification (file-based, authoritative).

Layout:  Concepts/<ID>/revision-NNN/{concept.json, description.md, *.png|jpg, approval.json}
Approval is bound to the exact revision AND a content hash (concept.json + description.md + all reference images),
so ANY edit invalidates it. Approval files are written only by Approve-Concept.py (a human-run tool); the worker never writes them.
"""
import json, hashlib, os, pathlib

STATES = ["Draft", "Preliminary concept approved", "Awaiting production approval", "Approved for production", "Changes requested",
          "Rejected", "In production", "Technically validated", "Awaiting supervisor review", "Awaiting owner review",
          "Accepted for Unity integration", "Archived"]
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
# fields that, if absent, make a production task BLOCKED (never invented by the model)
REQUIRED_FOR_PRODUCTION = ["id", "revision", "name", "category"]


def content_hash(rev_dir):
    h = hashlib.sha256()
    d = pathlib.Path(rev_dir)
    for p in sorted(d.iterdir()):
        if p.name == "approval.json" or p.is_dir(): continue
        if p.suffix.lower() in IMG_EXT or p.name in ("concept.json", "description.md"):
            h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()


def load_concept(rev_dir):
    d = pathlib.Path(rev_dir)
    c = json.loads((d / "concept.json").read_text(encoding="utf-8"))
    desc = d / "description.md"
    c["_description"] = desc.read_text(encoding="utf-8") if desc.exists() else c.get("description", "")
    refs = c.get("reference_images") or [p.name for p in sorted(d.iterdir()) if p.suffix.lower() in IMG_EXT]
    c["_images"] = [str(d / r) for r in refs if (d / r).exists()]
    c["_dir"] = str(d)
    c["_hash"] = content_hash(d)
    return c


def check_eligibility(rev_dir):
    """Returns (eligible, reason, concept). Production requires explicit owner approval of THIS content hash."""
    try:
        c = load_concept(rev_dir)
    except Exception as e:
        return False, "cannot load concept: %r" % e, None
    missing = [k for k in REQUIRED_FOR_PRODUCTION if k not in c]
    if missing:
        return False, "blocked: missing fields %s" % missing, c
    if not c["_description"].strip() and not c["_images"] and not c.get("dimensions_m"):
        return False, "blocked: no images, no description and no dimensions", c
    dec = owner_decision(rev_dir)
    if dec.get("decision") in ("rejected", "changes_requested"):
        return False, "rejected: owner decision '%s'%s" % (dec["decision"], (": " + dec["note"]) if dec.get("note") else ""), c
    if c.get("disposable_test") is True:
        return True, "disposable technical test concept (no owner approval needed)", c
    ap = pathlib.Path(rev_dir) / "approval.json"
    if not ap.exists():
        return False, "rejected: no approval.json (preliminary creative feedback is not production approval)", c
    try:
        a = json.loads(ap.read_text(encoding="utf-8"))
    except Exception:
        return False, "rejected: unreadable approval.json", c
    if a.get("approved_for_production") is not True or a.get("approved_by") != "owner":
        return False, "rejected: approval.json is not an owner production approval", c
    if a.get("concept_id") != c["id"] or a.get("revision") != c["revision"]:
        return False, "rejected: approval is for a different concept/revision", c
    if a.get("content_hash") != c["_hash"]:
        return False, "rejected: concept content changed since approval (outdated approval)", c
    return True, "approved for production by owner (hash verified)", c


def discover(concepts_root):
    out = []
    root = pathlib.Path(concepts_root)
    if not root.exists(): return out
    for cdir in sorted(p for p in root.iterdir() if p.is_dir()):
        revs = sorted(p for p in cdir.iterdir() if p.is_dir() and p.name.startswith("revision-"))
        if revs: out.append(str(revs[-1]))  # newest revision only; older revisions never auto-run
    return out


def owner_decision(rev_dir):
    """owner_decision.json (not part of the content hash): {decision: undecided|changes_requested|rejected, note, ts}."""
    p = pathlib.Path(rev_dir) / "owner_decision.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_approval(rev_dir, typed_id, via):
    """Records the OWNER's production approval for this exact revision + content hash.
    Only called by human-operated tools (Approve-Concept.py, Asset Studio after the owner types the concept ID).
    The worker and models never call this."""
    import time
    c = load_concept(rev_dir)
    if typed_id.strip() != c["id"]:
        raise ValueError("typed ID does not match the concept ID; nothing written")
    if c.get("disposable_test") is True:
        raise ValueError("disposable practice concepts do not take production approval")
    a = {"approved_for_production": True, "approved_by": "owner", "concept_id": c["id"], "revision": c["revision"],
         "content_hash": c["_hash"], "ts": time.time(), "via": via}
    (pathlib.Path(rev_dir) / "approval.json").write_text(json.dumps(a, indent=1), encoding="utf-8")
    return a
