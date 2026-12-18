"""Workforce 2.0 persistent store: task queue + concept catalog with revision-bound approvals (SQLite, stdlib only)."""
import sqlite3, json, time, hashlib

CONCEPT_STATES = ["Draft", "Needs Review", "Approved For Production", "In Production", "Produced",
                  "Needs Revision", "Rejected", "Archived"]
TASK_STATES = ["queued", "running", "done", "failed", "blocked", "cancelled"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS concepts(id TEXT, revision INTEGER, name TEXT, spec TEXT, spec_hash TEXT, state TEXT,
  created REAL, PRIMARY KEY(id, revision));
CREATE TABLE IF NOT EXISTS approvals(concept_id TEXT, revision INTEGER, spec_hash TEXT, approved_by TEXT, ts REAL, note TEXT);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, payload TEXT, priority INTEGER DEFAULT 5,
  state TEXT DEFAULT 'queued', attempts INTEGER DEFAULT 0, max_attempts INTEGER DEFAULT 2, concept_id TEXT, concept_rev INTEGER,
  is_test INTEGER DEFAULT 0, error TEXT, result TEXT, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS events(ts REAL, level TEXT, msg TEXT);
"""

def spec_hash(spec: dict) -> str:
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path); self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA); self.db.commit()

    def log(self, level, msg):
        self.db.execute("INSERT INTO events VALUES(?,?,?)", (time.time(), level, msg)); self.db.commit()

    # concepts -------------------------------------------------------
    def add_concept(self, cid, name, spec):
        rev = (self.db.execute("SELECT MAX(revision) FROM concepts WHERE id=?", (cid,)).fetchone()[0] or 0) + 1
        self.db.execute("INSERT INTO concepts VALUES(?,?,?,?,?,?,?)", (cid, rev, name, json.dumps(spec), spec_hash(spec), "Draft", time.time()))
        self.db.commit(); return rev

    def set_state(self, cid, rev, state):
        assert state in CONCEPT_STATES
        self.db.execute("UPDATE concepts SET state=? WHERE id=? AND revision=?", (state, cid, rev)); self.db.commit()

    def approve(self, cid, rev, by, note=""):
        """Human approval, bound to the exact revision + spec hash. Only call from the UI/user action."""
        c = self.db.execute("SELECT * FROM concepts WHERE id=? AND revision=?", (cid, rev)).fetchone()
        if not c: raise KeyError("no such concept revision")
        self.db.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?)", (cid, rev, c["spec_hash"], by, time.time(), note))
        self.set_state(cid, rev, "Approved For Production")

    def is_approved(self, cid, rev):
        c = self.db.execute("SELECT * FROM concepts WHERE id=? AND revision=?", (cid, rev)).fetchone()
        if not c or c["state"] not in ("Approved For Production", "In Production"): return False
        a = self.db.execute("SELECT 1 FROM approvals WHERE concept_id=? AND revision=? AND spec_hash=?", (cid, rev, c["spec_hash"])).fetchone()
        return a is not None

    # tasks ----------------------------------------------------------
    def enqueue(self, kind, payload, priority=5, concept_id=None, concept_rev=None, is_test=False):
        if not is_test and not self.is_approved(concept_id, concept_rev):
            raise PermissionError("production task requires an explicit approval of this exact concept revision")
        cur = self.db.execute("INSERT INTO tasks(kind,payload,priority,concept_id,concept_rev,is_test,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                              (kind, json.dumps(payload), priority, concept_id, concept_rev, int(is_test), time.time(), time.time()))
        self.db.commit(); return cur.lastrowid

    def next_task(self):
        r = self.db.execute("SELECT * FROM tasks WHERE state='queued' ORDER BY priority ASC, id ASC LIMIT 1").fetchone()
        if not r: return None
        # re-check approval at run time (revision may have changed / approval revoked)
        if not r["is_test"] and not self.is_approved(r["concept_id"], r["concept_rev"]):
            self.finish(r["id"], "blocked", error="approval no longer valid"); return self.next_task()
        self.db.execute("UPDATE tasks SET state='running', attempts=attempts+1, updated=? WHERE id=?", (time.time(), r["id"])); self.db.commit()
        return dict(r)

    def finish(self, tid, state, error=None, result=None):
        t = self.db.execute("SELECT attempts,max_attempts FROM tasks WHERE id=?", (tid,)).fetchone()
        if state == "failed" and t["attempts"] < t["max_attempts"]: state = "queued"   # bounded retry
        self.db.execute("UPDATE tasks SET state=?, error=?, result=?, updated=? WHERE id=?", (state, error, json.dumps(result) if result else None, time.time(), tid))
        self.db.commit()

    def recover(self):
        """After crash/restart: tasks left 'running' go back to queued (bounded by attempts)."""
        self.db.execute("UPDATE tasks SET state=CASE WHEN attempts>=max_attempts THEN 'failed' ELSE 'queued' END WHERE state='running'"); self.db.commit()
