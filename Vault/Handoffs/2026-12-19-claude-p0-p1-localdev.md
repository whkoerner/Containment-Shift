# Claude handoff - 2026-12-19 ~02:40 PT (P0 deployment, P1 bake, local developer v1)

**Repository:** `claude/local-workforce-v2` (PR #19, draft, do not merge without the owner). Laptop install = pushed head (VERSION.json). No astra/ or sol/ branch touched.

## Verified tonight (LOCAL = laptop / installed Studio)
- Installed Studio restarted. The running commit is proven equal to the installed one (startup stamp vs VERSION.json). Since then the Playground runner restarts Studio automatically when they differ.
- Approval blockers exercised through the Studio API on real sources: `uv_coverage_low`, `decimation_stalled` (forced fallback), and the new `bake_ray_misses`. CS-0009 passes technical QA. CS-0010 is correctly blocked.
- fast-simplification is reproducible: [[Dependencies]].
- Unity Playground rebuilt via the Studio and the screenshots inspected. Per-LOD textures are correct. A LOD-dependent AO darkening was found visually, root-caused, fixed and re-verified in Unity. See [[Decisions]] D-Claude-2026-12-19c and recipe R-0002.
- The local developer ran on the laptop. qwen2.5-coder:14b solved T001 autonomously (acceptance written first, isolated worktree, committed on `localdev/T001-…`, not pushed). Run 2 (loop v1.2) was running unattended at handoff.

## Where to look in the morning
- `Desktop\ContainmentShift-Workforce2\reports\devstudio-morning.md` (copied there at the end of each developer run). Raw data: `devstudio-work\reports\run-*.json`.
- Developer branches live only in `devstudio-work\repo` (isolated clone). Review with `git -C devstudio-work\repo log --all --oneline -10`. Nothing is pushed until a human decides.
- `48 - Stop local developer.cmd` stops it after the current step.

## Open, in recommended order
1. Review the developer's PASS diffs. If T002 passes, integrate the dimparse fix (real bug: compound feet+inches heights).
2. UV strategy for noisy/fur sources (CS-0010 micro-islands, 6-13% coverage).
3. Reprocess must carry concept dimensions (CS-0009 came out 1.0 m). Forward-axis normalisation.
4. Studio UI for reprocess/versions/QC. Reprocess CS-0002 Bellows (LOD1/2 have no maps of their own).
5. Developer: internet research step (Ollama web search needs an API key: owner decision on any account), more acceptance-first tasks, a Unity/C# task class, the queue claim-atomicity test from Astra's review.
6. Playground on URP + exposure control (flashlight blows out white albedo).
