# Claude - working memory (not authoritative)

**Assignment (owner, 2026-12-19):** Asset Studio production correctness, reliability, then the overnight local developer. See [[Roadmap]].

**Checkpoint 2026-12-19 ~02:30 PT:** branch `claude/local-workforce-v2` (PR #19, draft, never merge without the owner). The laptop install matches the pushed head (VERSION.json). Bulk production is paused.

**Lessons from this session**
- Compilation and test passes did not reveal the LOD AO defect; only looking at Unity screenshots did. Keep visual checks mandatory for any bake or material change.
- A recorded defect ("~5% bake misses") was a misattribution: dark source colour. Measure against the source before fixing.
- An old tolerance (25%) hid a real overshoot. Retune thresholds when the underlying method changes.
- Local models (qwen2.5-coder:14b) understand bugs but fail at exact search/replace indentation. Feedback must show the resulting code, and the loop must stop identical repetitions.

**Proposed next (not decided):** a UV strategy for noisy/fur sources; Studio UI for reprocess/versions; reprocess must carry concept dimensions; forward-axis normalisation; more developer tasks with acceptance tests written first.
