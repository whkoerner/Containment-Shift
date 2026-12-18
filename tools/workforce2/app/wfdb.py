"""Persistent task database (SQLite). Survives restarts: 'running'-type states are recovered on startup."""
import sqlite3, json, time

STATES = ["pending", "running", "validating", "repairing", "awaiting_review", "completed", "blocked", "failed", "cancelled"]
ACTIVE = ("running", "validating", "repairing")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, rev_dir TEXT, concept_id TEXT, revision INTEGER, content_hash TEXT,
  priority INTEGER DEFAULT 5, state TEXT DEFAULT 'pending', attempts INTEGER DEFAULT 0, repair_attempts INTEGER DEFAULT 0,
  checkpoint TEXT, error TEXT, outdir TEXT, result TEXT, created REAL, updated REAL, UNIQUE(rev_dir, content_hash));
CREATE TABLE IF NOT EXISTS history(ts REAL, task_id INTEGER, event TEXT, detail TEXT);
"""


class DB:
    def __init__(self, path):
        self.c = sqlite3.connect(path); self.c.row_factory = sqlite3.Row
        self.c.executescript(SCHEMA); self.c.commit()

    def hist(self, tid, event, detail=""):
        self.c.execute("INSERT INTO history VALUES(?,?,?,?)", (time.time(), tid, event, str(detail)[:2000])); self.c.commit()

    def add(self, rev_dir, concept_id, revision, content_hash, priority=5):
        try:
            cur = self.c.execute("INSERT INTO tasks(rev_dir,concept_id,revision,content_hash,priority,created,updated) VALUES(?,?,?,?,?,?,?)",
                                 (rev_dir, concept_id, revision, content_hash, priority, time.time(), time.time()))
            self.c.commit(); self.hist(cur.lastrowid, "queued"); return cur.lastrowid
        except sqlite3.IntegrityError:
            return None  # same revision content already queued

    def recover(self):
        n = self.c.execute("UPDATE tasks SET state='pending', updated=? WHERE state IN ('running','validating','repairing')", (time.time(),)).rowcount
        self.c.commit()
        if n: self.hist(None, "recovered", "%d interrupted tasks returned to pending" % n)
        return n

    def next_pending(self):
        r = self.c.execute("SELECT * FROM tasks WHERE state='pending' ORDER BY priority, id LIMIT 1").fetchone()
        return dict(r) if r else None

    def set(self, tid, state=None, **kw):
        sets, vals = ["updated=?"], [time.time()]
        if state: sets.append("state=?"); vals.append(state)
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
