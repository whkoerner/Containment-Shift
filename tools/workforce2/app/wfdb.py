"""Persistent task database (SQLite). Survives restarts: 'running'-type states are recovered on startup."""
import sqlite3, json, time, os, secrets

STATES = ["pending", "held", "running", "validating", "repairing", "awaiting_review", "completed", "rejected", "blocked", "failed", "cancelled"]
KINDS = ("produce", "correction", "regenerate", "refine")
ACTIVE = ("running", "validating", "repairing")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, rev_dir TEXT, concept_id TEXT, revision INTEGER, content_hash TEXT,
  priority INTEGER DEFAULT 5, state TEXT DEFAULT 'pending', attempts INTEGER DEFAULT 0, repair_attempts INTEGER DEFAULT 0,
  checkpoint TEXT, error TEXT, outdir TEXT, result TEXT, created REAL, updated REAL, UNIQUE(rev_dir, content_hash));
CREATE TABLE IF NOT EXISTS history(ts REAL, task_id INTEGER, event TEXT, detail TEXT);
"""


class DB:
    def __init__(self, path):
        self.c = sqlite3.connect(path, timeout=15); self.c.row_factory = sqlite3.Row
        self.owner = "%d:%s" % (os.getpid(), secrets.token_hex(4))  # identity of this connection's lease
        self.c.executescript(SCHEMA); self.c.commit()
        cols = {r[1] for r in self.c.execute("PRAGMA table_info(tasks)")}
        for col, ddl in (("kind", "TEXT DEFAULT 'produce'"), ("payload", "TEXT"), ("comfy_prompt_id", "TEXT"), ("lease_owner", "TEXT"), ("lease_ts", "REAL")):  # additive migration, old rows keep working
            if col not in cols: self.c.execute("ALTER TABLE tasks ADD COLUMN %s %s" % (col, ddl))
        self.c.commit()

    def hist(self, tid, event, detail=""):
        self.c.execute("INSERT INTO history VALUES(?,?,?,?)", (time.time(), tid, event, str(detail)[:2000])); self.c.commit()

    def add(self, rev_dir, concept_id, revision, content_hash, priority=5):
        try:
            cur = self.c.execute("INSERT INTO tasks(rev_dir,concept_id,revision,content_hash,priority,created,updated) VALUES(?,?,?,?,?,?,?)",
                                 (rev_dir, concept_id, revision, content_hash, priority, time.time(), time.time()))
            self.c.commit(); self.hist(cur.lastrowid, "queued"); return cur.lastrowid
        except sqlite3.IntegrityError:
            self.c.rollback()  # end the implicit transaction, or this connection keeps the write lock (blocks Asset Studio / other writers)
            return None  # same revision content already queued

    def add_followup(self, rev_dir, concept_id, revision, base_hash, kind, payload, priority=3):
        """Correction / regeneration task for an existing candidate. Unique key uses a suffix so it never collides with the production task."""
        assert kind in KINDS and kind != "produce"
        key = "%s#%s-%d" % (base_hash, kind, int(time.time() * 1000))
        cur = self.c.execute("INSERT INTO tasks(rev_dir,concept_id,revision,content_hash,priority,kind,payload,created,updated) VALUES(?,?,?,?,?,?,?,?,?)",
                             (rev_dir, concept_id, revision, key, priority, kind, json.dumps(payload), time.time(), time.time()))
        self.c.commit(); self.hist(cur.lastrowid, "queued", kind); return cur.lastrowid

    # ---- owner queue operations (used by Asset Studio). Never touch running tasks.
    def set_priority(self, tid, prio):
        self.c.execute("UPDATE tasks SET priority=?, updated=? WHERE id=?", (int(prio), time.time(), tid)); self.c.commit(); self.hist(tid, "priority", prio)

    def owner_op(self, tid, op):
        r = self.get(tid)
        if not r: return False, "no such task"
        st = r["state"]
        rules = {"remove": (("pending", "held", "blocked", "failed"), "cancelled"), "skip": (("pending", "held", "blocked"), "cancelled"),
                 "hold": (("pending",), "held"), "release": (("held",), "pending"), "retry": (("failed", "cancelled", "blocked"), "pending")}
        if op not in rules: return False, "unknown op"
        ok_from, to = rules[op]
        if st not in ok_from: return False, "cannot %s a task in state %s" % (op, st)
        extra = ", attempts=0, repair_attempts=0, error=NULL" if op == "retry" else ""
        self.c.execute("UPDATE tasks SET state=?, updated=?%s WHERE id=?" % extra, (to, time.time(), tid)); self.c.commit()
        self.hist(tid, "owner_" + op, "%s -> %s" % (st, to)); return True, to

    def history(self, tid=None, limit=200):
        q = "SELECT * FROM history" + (" WHERE task_id=?" if tid else "") + " ORDER BY ts DESC LIMIT ?"
        return [dict(r) for r in self.c.execute(q, ((tid, limit) if tid else (limit,)))]

    LEASE_TTL_S = 900

    def claim(self, tid):
        """Single admission boundary: atomically move ONE pending task to running under this connection's lease. False if another connection got it first."""
        self.c.execute("BEGIN IMMEDIATE")
        try:
            n = self.c.execute("UPDATE tasks SET state='running', lease_owner=?, lease_ts=?, updated=? WHERE id=? AND state='pending'", (self.owner, time.time(), time.time(), tid)).rowcount
            self.c.commit()
        except Exception: self.c.rollback(); raise
        if n: self.hist(tid, "claimed", self.owner)
        return bool(n)

    def claim_next(self):
        """Pick and claim the next pending task atomically (two connections can never receive the same id)."""
        self.c.execute("BEGIN IMMEDIATE")
        try:
            r = self.c.execute("SELECT * FROM tasks WHERE state='pending' ORDER BY priority, id LIMIT 1").fetchone()
            if not r: self.c.commit(); return None
            self.c.execute("UPDATE tasks SET state='running', lease_owner=?, lease_ts=?, updated=? WHERE id=?", (self.owner, time.time(), time.time(), r["id"])); self.c.commit()
        except Exception: self.c.rollback(); raise
        self.hist(r["id"], "claimed", self.owner); d = dict(r); d["state"] = "running"; d["lease_owner"] = self.owner; return d

    def recover(self, alive=None):
        """Return interrupted tasks to pending, but NEVER a task whose lease belongs to another live connection. alive(pid)->bool is supplied by the worker;
        without it a foreign lease counts as live for LEASE_TTL_S seconds after its last update."""
        n = 0; now = time.time()
        for r in self.c.execute("SELECT id, lease_owner, lease_ts, updated FROM tasks WHERE state IN ('running','validating','repairing')").fetchall():
            lo = r["lease_owner"]
            if lo and lo != self.owner:
                try: pid = int(lo.split(":")[0])
                except Exception: pid = None
                live = alive(pid) if (alive and pid is not None) else (now - (r["updated"] or r["lease_ts"] or 0) < self.LEASE_TTL_S)
                if live: continue
            self.c.execute("UPDATE tasks SET state='pending', lease_owner=NULL, lease_ts=NULL, updated=? WHERE id=?", (now, r["id"])); n += 1
        self.c.commit()
        if n: self.hist(None, "recovered", "%d interrupted tasks returned to pending" % n)
        return n

    def next_pending(self):
        r = self.c.execute("SELECT * FROM tasks WHERE state='pending' ORDER BY priority, id LIMIT 1").fetchone()  # read-only peek; workers must use claim_next()
        return dict(r) if r else None

    def set(self, tid, state=None, **kw):
        sets, vals = ["updated=?"], [time.time()]
        if state:
            sets.append("state=?"); vals.append(state)
            if state in ACTIVE: sets.append("lease_ts=?"); vals.append(time.time()); sets.append("lease_owner=COALESCE(lease_owner, ?)"); vals.append(self.owner)
            else: sets.append("lease_owner=NULL"); sets.append("lease_ts=NULL")
        for k, v in kw.items():
            sets.append(k + "=?"); vals.append(json.dumps(v) if isinstance(v, (dict, list)) else v)
        vals.append(tid)
        self.c.execute("UPDATE tasks SET " + ",".join(sets) + " WHERE id=?", vals); self.c.commit()
        if state: self.hist(tid, state, kw.get("error", ""))

    def get(self, tid):
        r = self.c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone(); return dict(r) if r else None

    def all(self):
        return [dict(r) for r in self.c.execute("SELECT * FROM tasks ORDER BY id")]

    def counts(self):
        return {r[0]: r[1] for r in self.c.execute("SELECT state, COUNT(*) FROM tasks GROUP BY state")}
