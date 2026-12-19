# Containment Shift — integrated game development workflow
Status: proposed operating plan for owner review, 2026-12-19. Does not supersede Vault, AGENTS.md, approved decisions or active ownership. No code changes.

## Evidence and constraints
Repository default main did not contain Vault paths. Reviewed candidate coordination vault at PR #30 head 70c8c696129e26c75a4070c9664a27c1287c4089 (Index, CurrentStatus, Architecture, Decisions), and Workforce.md on PR #19 head a899e8eed6c9dae347c2e15ac0267447c6eea8c3. PR #31 was unavailable through connector. These are candidate branches, not proof of merged integration.
- [PR #24](https://github.com/whkoerner/Containment-Shift/pull/24) head 727456dc: first-person Pump Annex, valve/breaker/gauge, grab/door, extraction, fixed facility manifest; 37 engine-free tests reported, Unity compile fix, runtime evidence pending in PR description.
- [PR #27](https://github.com/whkoerner/Containment-Shift/pull/27) head a7e5e75a: 30,000 deterministic layout comparison, service routing; 35 tests reported; physical routing, Unity, multiplayer and Studio integration pending.
- [PR #29](https://github.com/whkoerner/Containment-Shift/pull/29) head bba08a81: Excavation, breakable inspection panel, repairable ventilation link; 40 tests and baseline replay reported; runtime acceptance pending.
- [PR #19](https://github.com/whkoerner/Containment-Shift/pull/19): Studio hardware acceptance 23/23 reported, worker TRELLIS.2 runs and Bellows repair; unresolved creature rigging/animation, forward axis, triangle budget propagation, unattended production and mechanical asset comparisons.
- Existing NGO, pinned Unity 6000.6.7f1, host-owned critical facility state, versioned deterministic manifest, owner-driven movement debt, 10Hz simulation and zero additional procgen/destruction software spending remain constraints.

## Creative north star
1–4 engineers prepare, explore, diagnose/repair, survive escalating failures and entities, extract, bank resources and progress. Engineering interactions must drive tension; monsters and anomalies complicate decisions rather than replace the repair loop. Solo shares same simulation/content, with optional roguelike progression later. Tower is one candidate facility family, not a replacement for manifest-first generator. Minecraft-like combinatorial variation comes from compatible graphs, room modules, service networks, mission goals, hazards and encounters, not independent random placement.

## Operating cycle
1. Owner approves a player-facing outcome and acceptance scenario. Existing task catalog/queue is canonical; record research source, priority, dependencies, owner, budget and stop conditions.
2. Read vault and live heads, choose an isolated branch and exact integration baseline. Reserve shared contracts and files. One owner per contract; use adapters and placeholders while others work.
3. Design minimum complete mechanic; define units, stable IDs, input, authority, state lifecycle, failure and accessibility. Write acceptance tests before or alongside implementation.
4. Parallel implementation: gameplay greybox, deterministic domain/seed QA, and production asset package. Use placeholder geometry with the same bounds, sockets and interaction anchors. No dependency on finished art for gameplay.
5. Gate changes through isolated tests, Unity compile/EditMode/PlayMode, standalone builds, then host/client and real Windows play. Keep failure evidence, screenshots, logs, exact SHA, seed and versions. No claim of pass without evidence.
6. Integrator reviews compatibility and merges approved changes into a designated playable candidate only; smoke test again. Publish a build and a short owner-facing changelog plus known issues. Never merge experimental stacks blindly.
7. Observe playtesters; prioritize reproduced blockers and high-friction moments. Update canonical queue and vault, not parallel competing plans.

## Proposed milestone gates (not completion claims)
G0 Reliable baseline: reconcile #6/#9/#12/#17/#20/#24 dependencies; pin baseline and preserve rollback. Windows standalone Host/Join, Escape/Resume, disconnect/restart; host+1 and host+3; interaction contention, late join, impairment. Exit: documented playable build, no known critical blockers in scope.
G1 Engineering gym: one coolant/Flux repair station, valve/breaker/gauge, approved wrench/drill/socket interaction, failure timer, one reward and extraction; preserve existing cooling simulation rather than inventing conflicting currency/physics. Exit: complete 60-second repair task, clear feedback, server validates actions, reward exactly once, observed novice can understand loop.
G2 First horror shift: one sound-reactive enemy (patrol/investigate/pursue with tells and counterplay), player health, basic rescue, local noise events, environmental audio/lighting. Exit: repeatable survival/failure/extraction on same map, no unfair unavoidable attacks; mic optional.
G3 Facility variety: integrate existing deterministic graph/manifest and service routing, multi-floor traversal and seeded mission placement, room/door/stair/pipe kit, bounded destruction. Exit: existing baseline sweep preserved or intentional version bump; replay failures; actual Unity collision/navmesh/player and multiplayer tests; no blocked required routes. Research Wing and Excavation only when equipment and runtime gates pass.
G4 Complete cooperative contract: hub, ready/loadout, three-slot inventory, extraction/banking, quota and shift progression, pressure board, settings/clipboard, disconnect recovery. Exit: complete three-shift sequence with failure/restart, no duplicated rewards or stranded players. Scene structure based on actual existing contracts, not assumed names.
G5 Replayability/content: validated new objectives, monsters, room/utility families, dynamic director with budgets, rare crates and blueprint rewards; solo perk/depth progression reuses the core. Exit: run diversity measured, mandatory routes solvable, five-floor solo and multi-shift coop acceptance.
G6 Polish/release: adaptive Nemesis and optional consent-based mimicry, hallucinations, cosmetics/Steam, audiovisual effects and optimization only after stable loop. Exit: hardware performance budgets, accessible settings, save recovery, release platform/license review, external playtest. Do not require raw voice recording; synthetic fallback.

## Proposed ownership (confirm with current assignments)
- Wyatt: creative direction, mechanic and art acceptance, spending, scope and release decisions.
- Astra: integration lead, Unity playable candidate, network/session, gameplay, build/release validation and review. Reuse #24; do not rewrite shared contracts independently.
- SOL: isolated deterministic generation, simulation, service routing, destruction, independent quality/regression and evidence. Preserve #27/#29 checkpoints.
- Claude: Asset Studio, local Windows Blender/Ollama/ComfyUI production, asset library, asset import pipeline and laptop validation coordination. Owns production engine; separate SOL findings as reproducible reports/patches.
- Local workers: bounded generation, metadata, validation, reproducible test candidates and documentation via existing queue. Never grant final approvals, change production architecture, or execute arbitrary generated commands.
- One designated integrator coordinates shared changes and owner-approved merge sequence. Limit one active major task per agent; maintain an explicit handoff and blocked state. No duplicate production queues.

## Asset factory aligned to milestones
Request from gameplay contract -> reference + dimensions + functional anchors + triangle/material/rig/collision budgets -> owner concept approval -> library-first (commercially allowed) / parametric hard-surface / AI-assisted organic or texture route -> trusted Blender refine -> automated structural QA -> visual review -> Unity staging import -> gameplay acceptance -> versioned approved registry.
Mechanical props/rooms use precise procedural geometry, detachable moving parts and deterministic sockets; organic creatures may use reference-isolated TRELLIS.2 with manual/automated retopology and rigging checks; PBR/ControlNet/poster workflows support look development. Do not confuse AI quality score with approval.
First batch: coolant/Flux pipe modules, valve, breaker, gauge, tool rack, wrench/drill and sockets, extraction marker, doors and stairwell kit, warning signage. Then one rigged sound hunter and basic environment materials. Cosmetic variations and Nemesis modular parts later. Every asset records provenance/license, reference, seed/workflow hash, dimensions, +Z convention as agreed, transforms, pivot/socket spec, UVs, material/texture packing, triangle budgets/LODs, collision, rig/animation and review evidence. Reject missing/failed gates, preserve attempts. Budget concurrent GPU tasks for 12GB laptop; serialize GPU-heavy generation, cap attempts and record actual hardware performance; reserve machine availability for Unity tests.

## Research triage
Promote research through states Inbox -> assessed -> candidate -> approved task -> implementation -> verified -> shipped or deferred. Keep original code where available; condensed notes are not authoritative source or drop-in implementation. High priority: interaction/HUD/pause, pressure board, tools and noise, traversal and reliable extraction. Medium: threat director, crates, hub/quota, equipment and progression. Later: Nemesis, voice mimicry, cosmetics/Steam and elaborate cinematic effects. Use links within this folder for candidate details.
Proposed reusable contracts: gameplay event bus/noise events, IInteractable and validated intents, stable item/asset/deck IDs, facility snapshot, mutation descriptors, generation manifest, asset registry. Agree with existing owners before changes.

## Acceptance/report template
Task ID, owner, goal, source links, baseline SHA/branch, scope and files, dependencies, acceptance tests, test environment, exact seeds and replay commands, expected/actual results, logs/screenshots, risks and limitations, rollback, next owner. Status labels: not run / failed / passed with environment / blocked. Build-level evidence is distinct from engine-free tests.
This proposal was not implemented, tested or approved; no production branches, canonical task queue, or vault files were changed.
