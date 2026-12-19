"""Asset management department: lifecycle, trash, retention, dependency protection, storage reporting, production knowledge.

Design rules (owner-approved assignment "Asset Lifecycle and Storage Management"):
* Nothing is permanently deleted by default: removal means ARCHIVE (flag) or move to a recoverable Trash folder.
* Permanent deletion only happens (a) from Trash when the owner explicitly empties it, or (b) from automatic retention when the owner
  has explicitly enabled `allow_permanent_delete`.
* Every destructive action is previewed first (files, records, bytes) and checked against dependencies. A blocked item is never touched.
* Only paths inside the workspace/concepts roots, and never the protected names below, can be affected. AI model weights, installed
  dependencies, project source files, the task database and the library are outside this module's reach by construction.
* Deleting an asset writes a small knowledge record first, so what was learned (settings, timings, metrics, failures, repairs, feedback) survives.
"""
import json, os, pathlib, re, shutil, time

STAMP = "%Y-%m-%d %H:%M:%S"
LIFECYCLE_STATES = ["draft", "awaiting_approval", "approved", "in_production", "awaiting_review", "failed", "rejected", "archived", "trashed", "integrated"]
LIFECYCLE_LABELS = {"draft": "Draft", "awaiting_approval": "Awaiting approval", "approved": "Approved", "in_production": "In production", "awaiting_review": "Awaiting review",
                    "failed": "Failed", "rejected": "Rejected", "archived": "Archived", "trashed": "Trashed", "integrated": "Integrated into game"}
PROTECTED_NAMES = {"tasks.db", "tasks.db-wal", "tasks.db-shm", "Trash", "knowledge", "retention.json", "config.json", "VERSION.json"}
DEFAULT_RETENTION = {
    "allow_permanent_delete": False,  # must be turned on explicitly by the owner
    "low_disk_warn_gb": 30, "low_disk_block_gb": 10, "scheduled_cleanup": False,
    "policies": {
        "rejected_concepts": {"enabled": True, "days": 7, "label": "Rejected concepts"},
        "practice_assets": {"enabled": True, "days": 7, "label": "Disposable practice assets"},
        "failed_outputs": {"enabled": True, "days": 14, "label": "Failed generation outputs"},
        "superseded_revisions": {"enabled": True, "days": 30, "label": "Superseded concept revisions"},
        "unselected_candidates": {"enabled": True, "days": 30, "label": "Unselected candidates"},
        "temp_files": {"enabled": True, "days": 1, "label": "Temporary processing files"},
        "trash": {"enabled": True, "days": 30, "label": "Items in trash"}}}


# ------------------------------------------------------------------ category -> production method
CLASS_INFO = {
    "organic_creature": ("Organic creature", True, "Image-to-3D (ComfyUI/TRELLIS) from the approved concept, then optimisation and a creature rig. Needs a reference image or concept art; text-only briefs first get concept art generated."),
    "humanoid": ("Humanoid character", True, "Image-to-3D from the approved concept, then optimisation and a humanoid rig with the standard clip set."),
    "quadruped": ("Quadruped", True, "Image-to-3D from the approved concept, then optimisation and a quadruped rig. The quadruped rig template is less tested than the humanoid one."),
    "static_prop": ("Static prop", True, "Library modification if a licensed asset fits, otherwise image-to-3D or the parametric prop path; no rigging."),
    "interactive_machinery": ("Interactive machinery", True, "Trusted parametric generator families (machinery/modular parts) with named interaction points."),
    "modular_architecture": ("Modular architecture", True, "Modular room-kit generator (walls, floors, ceilings, doors) following the procgen module contracts."),
    "complete_room": ("Complete room", True, "Room assembly from the modular kit (room_assemble) plus room QA."),
    "functional_equipment": ("Functional equipment / infrastructure", True, "Deterministic trusted generators (handheld tools, valves, gauges, pumps, pipe family) with grip/pivot/socket metadata and self-QA; no creature rigging, no image-to-3D."),
    "industrial_environment": ("Industrial environment", True, "Deterministic architectural assembly (decks, stairs, catwalks, railings, equipment slots) with traversal-graph validation. Early prototype: plain boxes."),
    "linked_transforming": ("Linked / transforming asset", False,
                            "NOT SUPPORTED yet: forms that share a skeleton/topology and transform into each other need a linked-asset-family pipeline that does not exist. "
                            "Produce each form as a separate approved concept, or ask for this pipeline to be built.")}
_CLASS_RULES = [
    ("linked_transforming", r"transform|morph|shape[- ]?shift|linked (asset|famil|form)|phase\s?\d|second form|evolv|metamorphos"),
    ("industrial_environment", r"pumping station|pump station|multi-level|multi level|coolant station|industrial (environment|station)|catwalk"),
    ("functional_equipment", r"flashlight|\bwrench|spanner|\bvalve\b|gauge|\bpipe\b|elbow|reducer|\bdn\s?\d{2,3}\b"),
    ("quadruped", r"quadruped|four[- ]legged|on all fours|\b(dog|wolf|hound|boar|deer|bear|cat)\b"),
    ("humanoid", r"humanoid|biped|\bhuman\b|player character|survivor|\bnpc\b|marionette|arms and legs|fingers"),
    ("organic_creature", r"creature|monster|entity|animal|serpent|snake|widow|abomination|organic|tentacle|insect|beast|parasite|bellows|hostile"),
    ("complete_room", r"\b(room|laboratory|\blab\b|chamber|facility|annex|hall)\b"),
    ("modular_architecture", r"modular|\b(wall|floor|ceiling|doorway|door frame|corridor segment|pillar|bulkhead)\b"),
    ("interactive_machinery", r"machine|machinery|pump|generator|console|reactor|turbine|valve|lever|terminal|coolant|interactive|door\b|elevator|lift"),
]


def classify(category="", name="", description=""):
    """Returns {class, label, supported, method, source}. Category text wins, then name, then description; unknown => static_prop with source 'default'."""
    for src, txt in (("category", category), ("name", name), ("description", (description or "")[:3000])):
        t = (txt or "").lower()
        if not t.strip(): continue
        for cls, pat in _CLASS_RULES:
            if re.search(pat, t): return _class_rec(cls, src)
    return _class_rec("static_prop", "default (no category, name or description matched)")


def _class_rec(cls, source):
    label, ok, method = CLASS_INFO[cls]
    return {"class": cls, "label": label, "supported": ok, "method": method, "source": source}


def entity_kind(cls, disposable=False):
    """Filter group for the concept list."""
    if disposable: return "practice"
    return {"organic_creature": "creature", "humanoid": "creature", "quadruped": "creature", "interactive_machinery": "interactive",
            "modular_architecture": "environment", "complete_room": "environment", "industrial_environment": "environment", "functional_equipment": "interactive", "static_prop": "environment", "linked_transforming": "creature"}.get(cls, "other")


# ------------------------------------------------------------------ small helpers
def _read(p, default=None):
    try: return json.loads(pathlib.Path(p).read_text(encoding="utf-8-sig"))
    except Exception: return default


def _write(p, obj):
    p = pathlib.Path(p); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")


def du(p):
    """(bytes, files) of a file or directory tree."""
    p = pathlib.Path(p)
    if p.is_file(): return p.stat().st_size, 1
    tot = n = 0
    for root, _d, files in os.walk(p):
        for f in files:
            try: tot += os.path.getsize(os.path.join(root, f)); n += 1
            except OSError: pass
    return tot, n


def age_days(ts):
    return max(0.0, (time.time() - ts) / 86400.0)


def _parse_ts(s, fallback):
    try: return time.mktime(time.strptime(str(s)[:19], STAMP))
    except Exception: return fallback


def human(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB": return ("%d %s" % (n, u)) if u == "B" else ("%.1f %s" % (n, u))
        n /= 1024.0


class Manager:
    """ctx(): server-provided dict with live facts: active_tasks [{concept_id, rev_dir, outdir, state}], game_assets [ids/items], scan_dirs [paths], now."""

    def __init__(self, ws, concepts_root, ctx=None, extra_roots=None):
        self.ws = pathlib.Path(ws); self.croot = pathlib.Path(concepts_root); self.ctx = ctx or (lambda: {}); self.extra = extra_roots or {}
        self.trash = self.ws / "Trash"; self.know = self.ws / "knowledge"; self.cfgp = self.ws / "retention.json"

    # ---------------- config
    def retention(self):
        cur = json.loads(json.dumps(DEFAULT_RETENTION)); saved = _read(self.cfgp, {}) or {}
        for k in ("allow_permanent_delete", "low_disk_warn_gb", "low_disk_block_gb", "scheduled_cleanup"):
            if k in saved: cur[k] = saved[k]
        for name, pol in (saved.get("policies") or {}).items():
            if name in cur["policies"]: cur["policies"][name].update({k: v for k, v in pol.items() if k in ("enabled", "days")})
        return cur

    def save_retention(self, new):
        cur = self.retention()
        for k in ("allow_permanent_delete", "scheduled_cleanup"):
            if k in new: cur[k] = bool(new[k])
        for k in ("low_disk_warn_gb", "low_disk_block_gb"):
            if k in new: cur[k] = max(0.0, float(new[k]))
        for name, pol in (new.get("policies") or {}).items():
            if name in cur["policies"]:
                if "enabled" in pol: cur["policies"][name]["enabled"] = bool(pol["enabled"])
                if "days" in pol: cur["policies"][name]["days"] = max(0.0, float(pol["days"]))
        _write(self.cfgp, cur); return cur

    # ---------------- lifecycle (kept in lifecycle.json beside the concept so the content hash / approvals are untouched)
    def lc_path(self, concept_dir): return pathlib.Path(concept_dir) / "lifecycle.json"

    def lifecycle(self, concept_dir):
        d = _read(self.lc_path(concept_dir), {}) or {}
        return {"state": d.get("state"), "favorite": bool(d.get("favorite")), "protected": bool(d.get("protected")), "integrated": bool(d.get("integrated")),
                "history": d.get("history", [])[-30:], "note": d.get("note", "")}

    def set_lifecycle(self, concept_dir, **kw):
        p = self.lc_path(concept_dir); d = _read(p, {}) or {"history": []}
        for k, v in kw.items():
            if k == "state":
                if v is not None and v not in LIFECYCLE_STATES: raise ValueError("unknown lifecycle state %r" % v)
                if v != d.get("state"): d.setdefault("history", []).append({"ts": time.strftime(STAMP), "state": v})
                d["state"] = v
            elif k in ("favorite", "protected", "integrated"): d[k] = bool(v)
            elif k == "note": d[k] = str(v)[:500]
        _write(p, d); return self.lifecycle(concept_dir)

    # ---------------- safety / dependencies
    def _inside(self, p):
        """Only the workspace and the concepts root are ever deletable. extra_roots (model weights, Unity builds) are report-only."""
        return any(self._under(p, r) for r in (self.ws, self.croot))

    def check_target(self, p):
        """Raises ValueError for anything this module must never touch."""
        p = pathlib.Path(p)
        if not p.exists(): raise ValueError("not found: %s" % p)
        rp = p.resolve()
        if not self._inside(rp): raise ValueError("outside the managed workspace (never touched): %s" % p)
        if rp in (self.ws.resolve(), self.croot.resolve()): raise ValueError("a managed root itself cannot be removed: %s" % p)
        if rp.name in PROTECTED_NAMES: raise ValueError("protected system item (never touched): %s" % p.name)
        if self._under(rp, self.ws):
            parts = rp.relative_to(self.ws.resolve()).parts
            if parts and parts[0] in PROTECTED_NAMES: raise ValueError("protected system area (never touched): %s" % parts[0])
        return rp

    @staticmethod
    def _under(p, root):
        try: pathlib.Path(p).resolve().relative_to(pathlib.Path(root).resolve()); return True
        except ValueError: return False

    def dependencies(self, target, concept_id=None, concept_dir=None):
        """Blocking reasons (list of str). Empty list = safe to move to trash."""
        ctx = self.ctx() or {}; t = pathlib.Path(target); rp = t.resolve(); out = []
        cdir = pathlib.Path(concept_dir) if concept_dir else None
        if cdir is None:
            cur = rp
            while cur != cur.parent:
                if (cur / "lifecycle.json").exists() or (cur.parent == self.croot.resolve()): cdir = cur; break
                cur = cur.parent
        if cdir and self.lifecycle(cdir)["protected"]: out.append("Protected by the owner")
        if cdir and self.lifecycle(cdir)["integrated"]: out.append("Integrated into the game")
        for t2 in ctx.get("active_tasks", []):
            if (concept_id and t2.get("concept_id") == concept_id) or (t2.get("rev_dir") and self._under(t2["rev_dir"], rp)) or (t2.get("outdir") and (self._under(t2["outdir"], rp) or self._under(rp, t2["outdir"]))):
                out.append("Active production job #%s (%s) uses it or its checkpoints" % (t2.get("id", "?"), t2.get("state")))
        needles = {n for n in (concept_id, rp.name) if n and len(n) >= 4}
        for n in ctx.get("game_assets", []):
            if n in needles or (concept_id and str(n).startswith(str(concept_id))): out.append("Approved/staged game asset %s" % n)
        out += self._scan_refs(rp, needles, ctx)
        return list(dict.fromkeys(out))

    def _scan_refs(self, rp, needles, ctx):
        """Look for references from other live records (job checkpoints, playground staging, Unity prefabs/scenes/manifests, kits, shared assets)."""
        hits = []
        if not needles: return hits
        pats = [str(rp).lower().replace("\\", "/")] + [n.lower() for n in needles]
        for sd in ctx.get("scan_dirs", []):
            sd = pathlib.Path(sd)
            if not sd.exists(): continue
            kind = ctx.get("scan_kinds", {}).get(str(sd), "record")
            walker = [(str(sd.parent), [], [sd.name])] if sd.is_file() else os.walk(sd)
            for root, dirs, files in walker:
                if self._under(root, rp): dirs[:] = []; continue
                for f in files:
                    ext = f.lower().rsplit(".", 1)[-1]
                    if ext not in ("json", "prefab", "unity", "mat", "asset", "txt", "md"): continue
                    fp = os.path.join(root, f)
                    try:
                        if os.path.getsize(fp) > 4_000_000: continue
                        txt = open(fp, encoding="utf-8", errors="ignore").read().lower().replace("\\\\", "/").replace("\\", "/")
                    except OSError: continue
                    if any(p in txt for p in pats):
                        label = {"prefab": "Unity prefab", "unity": "Unity scene", "mat": "shared material", "asset": "Unity asset"}.get(ext, "job/kit/animation/transformation record" if kind == "record" else kind)
                        hits.append("Referenced by %s %s" % (label, fp))
                        break
                if len(hits) >= 6: return hits
        return hits

    # ---------------- knowledge (lightweight, survives deletion)
    def knowledge_record(self, concept_dir, extra=None):
        cd = pathlib.Path(concept_dir); src = cd
        if not (cd / "concept.json").exists():  # a concept folder: use its newest revision
            revs = sorted(p for p in cd.iterdir() if p.is_dir() and p.name.startswith("revision-")) if cd.is_dir() else []
            if revs: src = revs[-1]
        c = _read(src / "concept.json", {}) or {}
        rec = {"concept_id": c.get("id") or (cd.name if src != cd else cd.parent.name), "revision": c.get("revision"), "name": c.get("name"), "category": c.get("category"), "recorded": time.strftime(STAMP),
               "generation_settings": {k: c.get(k) for k in ("engine", "candidate_variants", "max_triangles", "rigging", "dimensions_m") if c.get(k) is not None},
               "owner_feedback": _read(src / "owner_decision.json", {}), "lifecycle": self.lifecycle(cd), "extraction_model": (_read(src / "extraction.json", {}) or {}).get("model")}
        if extra: rec.update(extra)
        return rec

    def save_knowledge(self, rec):
        p = self.know / ("%s-%s.json" % (rec.get("concept_id") or rec.get("item") or "item", time.strftime("%Y%m%d-%H%M%S")))
        _write(p, rec); return str(p)

    def knowledge_list(self):
        return [{"file": p.name, "concept_id": (_read(p, {}) or {}).get("concept_id"), "recorded": (_read(p, {}) or {}).get("recorded")} for p in sorted(self.know.glob("*.json"))] if self.know.exists() else []

    def remove_knowledge(self, concept_id):
        n = 0
        for p in (self.know.glob("%s-*.json" % concept_id) if self.know.exists() else []): p.unlink(); n += 1
        return n

    # ---------------- plan / trash / restore / purge
    def plan(self, targets):
        """targets: [{path, concept_id?, label?}] -> per-target preview with blockers, bytes, files. Nothing is changed."""
        out = []
        for t in targets:
            p = pathlib.Path(t["path"]); row = {"path": str(p), "label": t.get("label") or p.name, "concept_id": t.get("concept_id"), "bytes": 0, "files": 0, "blockers": [], "records": [], "error": None}
            try:
                rp = self.check_target(p); row["bytes"], row["files"] = du(rp)
                row["blockers"] = self.dependencies(rp, t.get("concept_id"), t.get("concept_dir"))
                if t.get("concept_dir") or (rp / "concept.json").exists() or (rp.parent / "concept.json").exists():
                    row["records"].append("lifecycle/approval/decision records in the same folder"); row["records"].append("a lightweight knowledge record is kept (settings, timings, metrics, failures, feedback)")
            except ValueError as e: row["error"] = str(e)
            row["allowed"] = not row["blockers"] and not row["error"]; out.append(row)
        return {"items": out, "total_bytes": sum(r["bytes"] for r in out if r["allowed"]), "allowed": sum(1 for r in out if r["allowed"]), "blocked": sum(1 for r in out if not r["allowed"])}

    def move_to_trash(self, targets, reason, knowledge=None):
        """Moves allowed targets into Trash/<id>/ with a manifest (reversible). Returns per-item results."""
        pl = self.plan(targets); results = []
        for row, t in zip(pl["items"], targets):
            if not row["allowed"]: results.append({"path": row["path"], "done": False, "why": "; ".join(row["blockers"]) or row["error"]}); continue
            src = pathlib.Path(row["path"]).resolve()
            kid = "%s__%s" % (time.strftime("%Y%m%d-%H%M%S"), re.sub(r"[^A-Za-z0-9_.-]", "_", t.get("concept_id") or src.name)[:60])
            n = 1
            while (self.trash / kid).exists(): n += 1; kid = "%s_%d" % (kid.rsplit("_", 1)[0] if n > 2 else kid, n)
            dest = self.trash / kid; dest.mkdir(parents=True)
            kn = None
            if t.get("concept_dir"):
                try: kn = self.save_knowledge(self.knowledge_record(t["concept_dir"], (knowledge or {}).get(str(src))))
                except Exception: kn = None
            shutil.move(str(src), str(dest / src.name))
            _write(dest / "manifest.json", {"id": kid, "ts": time.strftime(STAMP), "epoch": time.time(), "reason": reason, "original": str(src), "stored": src.name, "bytes": row["bytes"], "files": row["files"],
                                            "concept_id": t.get("concept_id"), "kind": t.get("kind"), "knowledge": kn})
            results.append({"path": str(src), "done": True, "trash_id": kid, "bytes": row["bytes"]})
        return results

    def list_trash(self):
        out = []
        for d in sorted(self.trash.iterdir(), reverse=True) if self.trash.exists() else []:
            m = _read(d / "manifest.json")
            if m: out.append(dict(m, age_days=round(age_days(m.get("epoch", time.time())), 2)))
        return out

    def restore(self, trash_id):
        d = self.trash / trash_id; m = _read(d / "manifest.json")
        if not m: raise ValueError("no such trash item")
        dest = pathlib.Path(m["original"])
        if dest.exists(): raise ValueError("cannot restore: %s already exists" % dest)
        if not self._inside(dest): raise ValueError("original location is outside the managed workspace")
        dest.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(d / m["stored"]), str(dest)); shutil.rmtree(d)
        return {"restored": str(dest), "bytes": m.get("bytes")}

    def empty_trash(self, ids=None, older_than_days=None):
        """PERMANENT. Caller (server) must have verified explicit confirmation."""
        freed = n = 0
        for m in self.list_trash():
            if ids is not None and m["id"] not in ids: continue
            if older_than_days is not None and m["age_days"] < older_than_days: continue
            d = self.trash / m["id"]
            if self.trash.resolve() not in d.resolve().parents: continue
            shutil.rmtree(d); freed += m.get("bytes") or 0; n += 1
        return {"deleted_items": n, "freed_bytes": freed}

    def archive(self, concept_dir): return self.set_lifecycle(concept_dir, state="archived")

    # ---------------- retention candidates
    def candidates(self, ignore_age=False, only=None):
        """Everything the retention policies would act on right now (no changes). Each: policy, path, concept_id, age_days, bytes, concept_dir?
        ignore_age/only: used by the manual bulk actions ('delete rejected concepts', ...), which ignore the age and the enabled switch."""
        pol = self.retention()["policies"]; ctx = self.ctx() or {}; out = []
        def add(policy, path, cid, age, **kw):
            if only and policy not in only: return
            if not ignore_age and (not pol[policy]["enabled"] or age < pol[policy]["days"]): return
            b, f = du(path); out.append(dict(policy=policy, path=str(path), concept_id=cid, age_days=round(age, 2), bytes=b, files=f, **kw))
        if self.croot.exists():
            for cdir in sorted(p for p in self.croot.iterdir() if p.is_dir()):
                revs = sorted(p for p in cdir.iterdir() if p.is_dir() and p.name.startswith("revision-"))
                if not revs: continue
                last = revs[-1]; c = _read(last / "concept.json", {}) or {}; lc = self.lifecycle(cdir)
                dec = _read(last / "owner_decision.json", {}) or {}
                if dec.get("decision") == "rejected": add("rejected_concepts", cdir, cdir.name, age_days(_parse_ts(dec.get("ts"), last.stat().st_mtime)), concept_dir=str(cdir), kind="concept")
                elif c.get("disposable_test"): add("practice_assets", cdir, cdir.name, age_days(_parse_ts((c.get("source") or {}).get("imported"), last.stat().st_mtime)), concept_dir=str(cdir), kind="concept")
                if lc["state"] == "rejected" and dec.get("decision") != "rejected": add("rejected_concepts", cdir, cdir.name, age_days(cdir.stat().st_mtime), concept_dir=str(cdir), kind="concept")
                for r in revs[:-1]: add("superseded_revisions", r, cdir.name, age_days(last.stat().st_mtime), concept_dir=str(cdir), kind="revision")
        rv = self.ws / "awaiting_review"
        for item in (sorted(p for p in rv.iterdir() if p.is_dir() and not p.name.startswith("_")) if rv.exists() else []):
            own = _read(item / "owner_review.json", {}) or {}
            acc = [k for k, v in own.items() if isinstance(v, dict) and v.get("decision") == "accept"]
            if acc:
                rec = _read(item / "asset_record.json", {}) or {}
                for cd in rec.get("candidates") or []:
                    if cd.get("name") in acc or cd.get("dir") in (".", "", None): continue
                    p = item / cd["dir"]
                    if p.exists() and p.is_dir(): add("unselected_candidates", p, item.name.split("_r")[0], age_days((item / "owner_review.json").stat().st_mtime), kind="candidate")
        od = self.ws / "outputs"
        for run in (od.glob("*/*/run-*/attempt-*") if od.exists() else []):
            a = _read(run / "attempt.json", {}) or {}
            if str(a.get("status") or "").lower() in ("failed", "invalid", "rejected") or (a.get("failures") and not a.get("valid")):
                add("failed_outputs", run, run.parts[-4] if len(run.parts) > 4 else None, age_days(run.stat().st_mtime), kind="failed attempt")
        for tdir in (self.ws / "tmp", self.ws / "_tmp", self.ws / "temp"):
            if tdir.exists():
                for p in tdir.iterdir(): add("temp_files", p, None, age_days(p.stat().st_mtime), kind="temp")
        if self.trash.exists() and not only:
            for m in self.list_trash():
                if pol["trash"]["enabled"] and m["age_days"] >= pol["trash"]["days"]: out.append(dict(policy="trash", path=str(self.trash / m["id"]), concept_id=m.get("concept_id"), age_days=m["age_days"], bytes=m.get("bytes") or 0, files=m.get("files") or 0, kind="trash", trash_id=m["id"]))
        return out

    def cleanup_preview(self):
        cands = self.candidates(); rows = []
        for c in cands:
            if c["policy"] == "trash": rows.append(dict(c, allowed=True, blockers=[], action="permanent delete" if self.retention()["allow_permanent_delete"] else "kept (permanent deletion is not enabled)")); continue
            pl = self.plan([{"path": c["path"], "concept_id": c.get("concept_id"), "concept_dir": c.get("concept_dir"), "kind": c.get("kind")}])["items"][0]
            rows.append(dict(c, allowed=pl["allowed"], blockers=pl["blockers"] or ([pl["error"]] if pl["error"] else []), action="move to recoverable trash" if pl["allowed"] else "skipped"))
        return {"items": rows, "reclaimable_bytes": sum(r["bytes"] for r in rows if r["allowed"] and not r["action"].startswith("kept")), "permanent_delete_enabled": self.retention()["allow_permanent_delete"]}

    def run_cleanup(self):
        cfg = self.retention(); moved = []; skipped = []; purged = {"deleted_items": 0, "freed_bytes": 0}
        for c in self.candidates():
            if c["policy"] == "trash": continue
            res = self.move_to_trash([{"path": c["path"], "concept_id": c.get("concept_id"), "concept_dir": c.get("concept_dir"), "kind": c.get("kind")}], "retention: %s (%.1f days old)" % (c["policy"], c["age_days"]))
            (moved if res[0]["done"] else skipped).append(dict(res[0], policy=c["policy"]))
        if cfg["allow_permanent_delete"] and cfg["policies"]["trash"]["enabled"]:
            purged = self.empty_trash(older_than_days=cfg["policies"]["trash"]["days"])
        return {"moved_to_trash": moved, "skipped": skipped, "purged": purged, "permanent_delete_enabled": cfg["allow_permanent_delete"]}

    # ---------------- storage
    CATS = ["source_meshes", "optimized_assets", "textures", "animations", "candidates", "temporary", "archived", "trash", "ai_models", "unity_builds", "other_workforce"]

    def storage(self, disk_path=None):
        cats = {k: 0 for k in self.CATS}; archived = set()
        if self.croot.exists():
            for cdir in self.croot.iterdir():
                if cdir.is_dir() and self.lifecycle(cdir)["state"] == "archived": archived.add(cdir.resolve())
        for root, dirs, files in os.walk(self.ws):
            rr = pathlib.Path(root); low = str(rr).lower().replace("\\", "/")
            if rr == self.trash: continue
            if rr.resolve() in archived:
                cats["archived"] += du(rr)[0]; dirs[:] = []; continue
            if rr == self.trash.parent and False: pass
            if self.trash in rr.parents or rr == self.trash: continue
            for f in files:
                fp = os.path.join(root, f)
                try: sz = os.path.getsize(fp)
                except OSError: continue
                e = f.lower().rsplit(".", 1)[-1] if "." in f else ""
                if "/tmp" in low or "/_tmp" in low or "/temp" in low or e in ("tmp", "part"): cats["temporary"] += sz
                elif e in ("mp4", "gif", "webm", "anim") or "/animations" in low: cats["animations"] += sz
                elif e in ("png", "jpg", "jpeg", "webp", "tga", "exr") and not any(s in f.lower() for s in ("_front", "_side", "_rear", "_three_quarter", "_top", "preview")) and ("texture" in low or "tex" in f.lower() or "basecolor" in f.lower() or "normal" in f.lower()): cats["textures"] += sz
                elif "/candidate" in low or "/attempt-" in low or "/run-" in low: cats["candidates"] += sz
                elif e in ("glb", "fbx", "blend", "obj") and ("raw" in f.lower() or "/comfy" in low): cats["source_meshes"] += sz
                elif e in ("glb", "fbx", "blend", "obj"): cats["optimized_assets"] += sz
                else: cats["other_workforce"] += sz
        if self.trash.exists(): cats["trash"] = du(self.trash)[0]
        for k, p in self.extra.items():
            if k in cats and pathlib.Path(p).exists(): cats[k] += du(p)[0]
        dp = pathlib.Path(disk_path or self.ws)
        try: tot, used, free = shutil.disk_usage(dp)
        except Exception: tot = used = free = 0
        recl = self.cleanup_preview()["reclaimable_bytes"] + cats["trash"]
        ret = self.retention(); gb = free / 2**30
        status = "blocked" if gb < ret["low_disk_block_gb"] else "low" if gb < ret["low_disk_warn_gb"] else "ok"
        return {"categories": cats, "workforce_total": sum(v for k, v in cats.items() if k not in ("ai_models", "unity_builds")), "disk_total": tot, "disk_free": free, "free_gb": round(gb, 1),
                "reclaimable": recl, "disk_status": status, "warn_gb": ret["low_disk_warn_gb"], "block_gb": ret["low_disk_block_gb"]}

    def can_start_production(self):
        s = self.storage()
        if s["disk_status"] == "blocked": return False, "Only %.1f GB free (below the %.0f GB limit): new production jobs are paused to avoid corrupted outputs. Free space in Storage & cleanup." % (s["free_gb"], s["block_gb"])
        return True, ("Low disk space: %.1f GB free" % s["free_gb"]) if s["disk_status"] == "low" else "ok"
