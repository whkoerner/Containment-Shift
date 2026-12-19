---
title: Game Creator Studio master roadmap (reconciled)
project: Containment Shift
owner: Claude (Workforce 2.0 / Asset Studio / local developer); gameplay = Astra; procgen/asset quality = Sol
updated: 2026-12-19 02:10 PT
source: owner's "Game Creator Studio - Master Development Assignment" (2026-12-19), persisted here as a prioritized roadmap
---

# Master roadmap, reconciled against actual work

This roadmap is not a single-session instruction. **Principle:** AI handles reasoning and creative judgement, verified knowledge guides it, deterministic software runs established operations, and real execution provides verification. Labels follow the owner's scale. Evidence tags follow [[CurrentStatus]]: LOCAL = laptop or installed Studio, SANDBOX = Linux, no GPU/Unity.

Legend: **PV** production validated · **IMP** implemented and verified (LOCAL) · **IMP-U** implemented, unverified on the laptop or Studio · **PART** partial · **NOT** not implemented · **BLK** blocked

## Execution order (owner)
- **P0 production correctness:** checkpoints, LOD/texture/geometry/Unity defects, regression coverage, reprocess representative assets
- **P1 reliability:** structured tools, input validation, deterministic operations, job states, recovery, versioning, installed-Studio validation
- **P2 technical intelligence:** research tools, indexed retrieval, recipe format, agent working memory, capability registry
- **P3 local autonomous developer:** model benchmark, isolated env, minimal Development Studio, one tested task, overnight mode, morning report
- **P4 professional assets:** semantic PBR, acquisition, modular infrastructure, rendering, rigging, animation modules
- **P5 creatures:** fur, biological shaders, eyes, nonhuman rigs, Animation Rigging, ground IK, locomotion, transformation
- **P6 flagship:** friendly fluffy cat with transformation
- **P7 continuous expansion**

Bulk asset production stays **paused** until the P0 quality gates pass. Targeted diagnostic jobs are allowed.

## Status by capability (section numbers refer to the assignment)

| # | Capability | Status | Evidence / gap |
|---|---|---|---|
| 2 | State recovery, checkpoints, ownership | IMP | PR #19 head verified live; laptop deploy byte-compared to the repo; rollback dirs under `backups/pre-update-*`. Astra's #19 false-ready probe passes. |
| 4 | Blender LOD visibility (LOD0 only, others preserved and hidden) | IMP | LOCAL reprocess job: `blend_state` visible = LOD0 only, source and LODs hidden. |
| 4 | Unity per-LOD material assignment | IMP | LOCAL Playground 2026-12-19: four separate materials, textures land correctly on every LOD of CS-0010 (screenshots). Not yet URP. |
| 4 | Decimation (quadric, fail-closed) | IMP | LOCAL: targets hit exactly (35000/17998/7000/1998). Fallback stall is a blocker. Tolerance tightened to 10%. |
| 4 | AO bake LOD-independent | IMP | Root cause found from Playground screenshots (AO 102/64/54/41 across LODs). Fixed and verified in Unity (before/after). Regression test. |
| 4 | Texture baking: ray misses | IMP | CS-0009's black texels are genuine dark colour. Real misses (<=0.54%) are measured per LOD, escalated, filled, and block above 2%. LOCAL: CS-0009 passes technical QA; Unity shows it correct on all LODs. |
| 4 | UV quality for noisy/fur sources (CS-0010 6-13% coverage, micro-islands) | PART | Detected and blocked (`uv_coverage_low`). Not yet fixed. |
| 4 | Geometry refinement (shard-like TRELLIS fur surfaces) | PART | Smooth-shading fallback only. Remeshing/retopo evaluation not started. |
| 5 | Reprocessing without regeneration | IMP | `/api/jobs/reprocess_source` (LOCAL, 3 jobs tonight, about 40 s each). `app/reprocess.py` (refined-pN, history). |
| 5 | Version history, before/after views, rollback, UI controls | PART | Versioned folders exist. No Studio UI, no comparison view. |
| 6 | Professional asset acquisition planner | PART | 16 CC0 Poly Haven assets with license records. No planner, no ambientCG/Kenney/Quaternius. |
| 7 | Semantic PBR material profiles | NOT | Roughness is still derived heuristically from albedo. |
| 8 | Vault domains + agent working memory | PART | One vault. `Vault/Agents/` holds non-authoritative working memory (Claude, Ollama developer). No domain split yet. |
| 9 | Lightweight retrieval (FTS5 etc.) | IMP | `tools/devstudio/knowledge.py`: FTS5/BM25 over Vault, docs and recipes, recipes boosted, bounded budget, term-frequency fallback without FTS5. Used by every developer prompt (LOCAL). Not benchmarked for retrieval accuracy yet. |
| 10 | Controlled internet research for Ollama | NOT | |
| 11 | Technical recipe library | PART | Format defined (`tools/devstudio/recipes/README.md`, all required fields). R-0001 quadric LOD decimation, R-0002 source-AO transfer, R-0003 per-LOD materials, all production-validated tonight. |
| 12 | Deterministic capability interfaces + registry | PART | Trusted generators/refine/rig scripts and the provider registry exist. No unified capability registry. |
| 13 | Structured production specifications | PART | Worker JSON-schema specs, equipment schema. Not Pydantic, not across all categories. |
| 14 | Capability-based planner | NOT | |
| 15-23 | Fur, biological shaders, eyes, nonhuman rigging, Animation Rigging, secondary motion, ground IK, transformation | NOT / PART | Rigging: humanoid rig library + SkinTokens provider (gates 1-8 LOCAL PASS). Face bones opt-in, not accepted. Everything else NOT. |
| 24 | Flagship fluffy cat | BLK | Blocked by UV/fur-surface quality and fur rendering (P5). CS-0010 is now a recognisable textured cat at every LOD. |
| 26 | Automated QC: diagnostic views + deterministic checks | PART | 5 Blender views per refine, Unity autoshots per LOD, mesh QA, fail-closed gate. No local vision scoring of results yet. |
| 27 | Explicit job states, persistence, resume | IMP-U | Pipeline stages, evidence-on-resume, crash-at-final-attempt fails. Astra's probe passes (SANDBOX). Open: two queue connections can both read the same pending task. Claim atomicity needs a test. |
| 28 | Pre-execution validation + bounded repair | PART | Stage strategies, bounded retries. No failure knowledge base. |
| 29 | Regression tests + golden assets | PART | 19 modules pass (SANDBOX). No golden-asset set. |
| 30 | Separate Game Development Studio | PART | v1 loop, no UI: `tools/devstudio` (isolated clone/worktree, approved backlog, acceptance-first, allow-listed edits, fixed tests, bounded repair, commit only, resource pauses, STOP, morning report). Reuses the safety ideas of Astra's #21. LOCAL run 1: qwen2.5-coder:14b PASSED T001 autonomously. |
| 31 | Local reasoning model benchmark | PART | The developer runs each task per model (qwen2.5-coder:14b, gemma4:26b, qwen3.5:9b) on real repo tasks. Results in [[Agents/OllamaDeveloper]]. Hardware: Core Ultra 9 275HX, 31.4 GB RAM, RTX 5070 Ti 12 GB. |
| 32-36 | Engineering loop, overnight backlog, git isolation, overnight mode, morning report | IMP-U | Loop, backlog (T001/T002), `localdev/*` isolation, GPU-temperature/disk/asset-worker pauses, sleep prevention, morning report: implemented and running LOCAL. No internet research step and no Unity/C# tasks yet. |
| 37 | Studio interfaces | PART | Asset Studio has gallery, monitor, settings, Unity tab and providers. No reprocess/version/QC panels. No Development Studio UI. |
| 40 | First checkpoint acceptance (12 criteria) | PART | Done: 1, 2, 3, 6, 7 (recipe format), 8 (FTS5 retrieval), 12 (T001 implemented, tested and committed by a local model in isolation). Partly: 4 (CS-0009/CS-0010), 5, 10 (structured edit interface), 11 (benchmark running). Open: 9 (internet research). |

## Next, in dependency order
1. ~~P1: CS-0009 bake misses~~ done 02:20 (misattribution; miss handling implemented and verified LOCAL). Follow-ups: reprocess must carry concept dimensions; forward-axis normalisation.
2. P1/P2: a UV strategy for noisy/fur sources (micro-islands, then coverage). Measure on CS-0010 and CS-0009.
3. P2 (owner's P2): Studio UI for reprocess, versions and QC; reprocess CS-0002 (Bellows) so its LODs get their own maps.
4. P3 foundation (owner's overnight priority, in parallel once P1 is stable): recipe format + FTS5 retrieval over the vault, then a minimal local developer loop on an isolated `localdev/*` worktree, reusing Astra's #21 trial harness. One bounded task: compile, test, commit, morning report. Never merges.
