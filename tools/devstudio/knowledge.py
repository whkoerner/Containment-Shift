"""Lightweight project knowledge retrieval for the local developer: SQLite FTS5 (BM25) over the vault, docs and technical recipes.
No embeddings, no server. Chunks are split on markdown headings and capped; queries return bounded context.
    python knowledge.py build <repo_root> <db>      python knowledge.py query <db> "text" [k]"""
import pathlib, re, sqlite3, sys

GLOBS = ("Vault/**/*.md", "docs/**/*.md", "AGENTS.md", "tools/devstudio/recipes/*.md", "tools/workforce2/*.md", "tools/workforce2/studio/*.md")
CHUNK = 1400


def chunks(text):
    parts = re.split(r"(?m)^(?=#{1,3} )", text); out = []
    for p in parts:
        p = p.strip()
        while len(p) > CHUNK:
            cut = p.rfind("\n", 0, CHUNK); cut = cut if cut > 200 else CHUNK; out.append(p[:cut]); p = p[cut:].strip()
        if p: out.append(p)
    return out


def build(root, db):
    root = pathlib.Path(root); con = sqlite3.connect(db); con.execute("DROP TABLE IF EXISTS k")
    try: con.execute("CREATE VIRTUAL TABLE k USING fts5(path, kind, body, tokenize='porter unicode61')")
    except sqlite3.OperationalError: con.execute("CREATE TABLE k (path, kind, body)")   # SQLite without FTS5: plain table, scored in Python
    n = 0
    for g in GLOBS:
        for f in sorted(root.glob(g)):
            kind = "recipe" if "recipes" in f.parts else ("rule" if f.name in ("AGENTS.md", "Decisions.md", "DECISIONS.md") else "doc")
            for c in chunks(f.read_text(encoding="utf-8", errors="replace")):
                con.execute("INSERT INTO k VALUES (?,?,?)", (str(f.relative_to(root)).replace("\\", "/"), kind, c)); n += 1
    con.commit(); con.close(); return n


def query(db, text, k=6, budget=6000):
    """Top-k chunks by BM25 for the words in `text` (OR query, stop-words dropped), recipes boosted, total length bounded by `budget`."""
    words = [w for w in re.findall(r"[A-Za-z0-9_]{3,}", text.lower()) if w not in {"the", "and", "for", "with", "that", "this", "from", "must", "are", "not"}]
    if not words: return []
    q = " OR ".join('"%s"' % w for w in dict.fromkeys(words))
    con = sqlite3.connect(db)
    try: rows = con.execute("SELECT path, kind, body, bm25(k) - (CASE kind WHEN 'recipe' THEN 2.0 ELSE 0 END) AS s FROM k WHERE k MATCH ? ORDER BY s LIMIT ?", (q, k * 3)).fetchall()
    except sqlite3.OperationalError:   # fallback scoring: term frequency, recipes boosted
        sc = lambda b, kd: -(sum(b.lower().count(w) for w in words) + (3 if kd == "recipe" else 0))
        rows = sorted(((p, kd, b, sc(b, kd)) for p, kd, b in con.execute("SELECT path, kind, body FROM k")), key=lambda r: r[3])[:k * 3]; rows = [r for r in rows if r[3] < 0]
    con.close()
    out, used = [], 0
    for path, kind, body, s in rows:
        if len(out) >= k or used + len(body) > budget: continue
        out.append({"path": path, "kind": kind, "text": body}); used += len(body)
    return out


if __name__ == "__main__":
    if sys.argv[1] == "build": print(build(sys.argv[2], sys.argv[3]), "chunks")
    else:
        for r in query(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 6): print("==", r["path"], r["kind"]); print(r["text"][:400])
