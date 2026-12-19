# Claude · Workforce 2.0 local implementation · 18 December 2026

Owner assignment 04:00 PT ("Local Asset Studio Implementation, Production Readiness and Astra Coordination"). Branch `claude/local-workforce-v2` (PR #19).

**Ownership (owner directive):** Claude owns the local Workforce 2.0 implementation, Asset Studio, Ollama, ComfyUI, Blender MCP, laptop hardware tests and overnight asset production. Astra Ultra owns gameplay, Unity architecture and advanced algorithms; Sol is inactive.

**Astra claims seen (live heads 04:05 PT):** WF2-Q01 `astra/autonomous-quality` at 26662c8 and WF2-Q02 on `astra/integration-log` at a8b8072. Both are claim/vault commits only; `astra/studio-tournament` does not exist yet. The owner reports Astra stopped on its usage limit. Claude therefore builds the output-access, attempt-history and simple comparative selection that the owner asked for now, inside the existing worker. It uses no tournament framework. The scorer is one function (`comfy_worker.judge`) and the selection one function (`_best`), so a tested Astra tournament can replace them. Claude edits no astra/ branch.

**For Astra (WF2-Q01/Q02), facts to build on:** `production/output/<concept>/rev-NNN/run-*/attempt-NN/attempt.json` is the per-attempt record (reference crop, seed, prompt id, raw GLB, refined dirs, repairs, judge, warnings, failures). `attempts_index.json` lists a run. Review folders are never overwritten (`awaiting_review/_history`). The original Bellows (CS-0002 r001) raw GLBs, refined .blend files and the reference revision are untouched on the laptop.
