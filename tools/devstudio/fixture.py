"""Deterministic stand-in for the model (tests only): exercises the loop without Ollama. T002's first answer is deliberately invalid
(search text not in the file) to prove rejection + repair; the second is a correct fix."""
CALLS = {}
T001 = [{"path": "tools/workforce2/opt_profiles.py", "search": 'P = json.load(open(pathlib.Path(__file__).parent / "profiles" / "optimization_profiles.json"))',
         "replace": 'P = json.loads((pathlib.Path(__file__).parent / "profiles" / "optimization_profiles.json").read_text(encoding="utf-8"))'}]
T002_BAD = [{"path": "tools/workforce2/app/dimparse.py", "search": "    for m in _TRIPLE.finditer(text):", "replace": "    for m in _TRIPLE.finditer(text):\n    marker = 1"}]
T002_BAD_SAME = T002_BAD
T002_GOOD = [{"path": "tools/workforce2/app/dimparse.py", "search": "LONGUNIT = {",
              "replace": "_COMPOUND = re.compile(_NUM + r\"\\s*(feet|foot|ft|')\\s*\" + _NUM + r\"\\s*(inches|inch|in|\\\")(\\s|$|[.,;])\", re.I)\nLONGUNIT = {"},
             {"path": "tools/workforce2/app/dimparse.py", "search": "    for m in _TRIPLE.finditer(text):",
              "replace": "    text = _COMPOUND.sub(lambda m: \"%.4f m%s\" % (_to_m(m.group(1), m.group(2)) + _to_m(m.group(3), m.group(4)), m.group(5)), text)\n    for m in _TRIPLE.finditer(text):"}]


def ask(cfg, model, messages, opts=None):
    tid = messages[1]["content"].split()[1].rstrip(":"); n = CALLS[tid] = CALLS.get(tid, 0) + 1
    if model == "fixture-thinker" and n == 1:   # first answer: thinking only, context exhausted (as gemma4:26b did on 2026-12-19)
        import sys; dl = sys.modules["__main__"] if hasattr(sys.modules["__main__"], "ModelOutputError") else __import__("devloop"); raise dl.ModelOutputError({"done_reason": "length", "thinking_chars": 30000, "content_chars": 0}, "empty answer")
    if model == "fixture-thinker" and n == 2:
        import sys; dl = sys.modules["__main__"] if hasattr(sys.modules["__main__"], "ModelOutputError") else __import__("devloop"); raise dl.ModelOutputError({"done_reason": "stop", "thinking_chars": 30000, "content_chars": 0}, "empty answer")
    if tid == "T001": edits = T001
    elif model == "fixture-stubborn": edits = T002_BAD_SAME   # repeats the identical broken edit forever
    else: edits = T002_BAD if n == 1 else T002_GOOD
    return {"analysis": "fixture %s call %d" % (tid, n), "edits": edits}, {"seconds": 0.0, "eval_tokens": 0, "prompt_tokens": 0, "tok_per_s": None}
