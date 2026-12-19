---
title: Decisions
project: Containment Shift
---

# Decisions

The [canonical decision log](../docs/DECISIONS.md) holds the full rationale, status, and prerequisites. Record decisions there and keep the relevant summary here.

| Decision | Rationale |
|---|---|
| Proposed in D-006. Keep the root-layout Annex on the stack declared by its own project settings and package manifest. | Preserve the demonstrated movement and session behavior while checking the imported stack against the next gameplay gates. The older nested prototype retains its own historical editor and networking proposals. |
| Keep owner-driven avatar movement and host-owned facility state as separate contracts. | The prototype already moves avatars through the local owner. Shared equipment and future pressure state need one authority to resolve contested actions. |
| Keep Unity activation material in approved secret storage. | The repository and vault contain project documentation. Authorized CI workflows consume Actions secrets where configured. Local Windows playtests use the Unity Hub session on the test machine. |
| D-007: NGO stays for Gate A; FishNet deferred (owner, 2026-12-17). | NGO already runs the Annex. Reopen only on a measured Gate A limitation. |
| D-008: Doors, ownership, inventory and damage are host-written; clients send revisioned requests. | One authority resolves contested actions once. Door only so far, NOT RUN. |
| D-009: Owner-driven movement accepted as technical debt. | Fast to build; the host cannot validate it, so it is not production-ready (TD-001). |
| D-010: UDP loopback proxy for impairment, verified per run, labeled simulated. | NGO's simulator is a no-op in 2.13.3. |
| D-011: Procedural generation is manifest-first and deterministic, with versioned seeds (owner directive + Claude, 2026-12-17). | Host manifest is authoritative; separate seed streams keep content additions from rerolling worlds. See [[ProcGen]]. |

See [[Architecture]] for the current contracts and [[CurrentStatus]] for the next validation.

## ProcGen profile implementation

The owner JSON imports through schema 1. Runtime schema 2 serializes an immutable rating snapshot. Profile identity is separate from calibration identity and seed derivation. New wire metadata requires a coordinated schema revision with Claude.

The first coolant model uses integer mL/tick and joules above ambient. The closed loop returns coolant and moves losses into a tracked spill. A protected pickup reserve lets players recover from a late response. The overlay version is independent of CSPG 1. See the detailed [canonical decision](../docs/DECISIONS.md#d-012-owner-profile-and-coolant-overlay).

The tests now build the domain and test fixtures as separate .NET assemblies, matching Unity's assembly boundary. The intent-to-station lookup is shared through `CoolingSimulation.TryGetTargetKind`.

## Workforce 2.0 engine decisions (Claude, 2026-12-18)
ComfyUI (localhost-only, paid API nodes off, hash-pinned workflows, native TRELLIS.2 nodes) is a production engine beside parametric Blender and asset modification, on the same SQLite queue. Pixal3D weights stay undownloaded until the owner accepts the gated-weights terms. Generated meshes are never game-ready until Blender refinement and owner review pass. Preliminary decision, not owner-approved.


## Workforce ownership and quality rules (owner, 2026-12-18 04:00 PT; rules proposed by Claude)
Owner: Claude owns local Workforce 2.0 / Asset Studio / laptop production; Astra owns gameplay, Unity and advanced algorithms; Sol inactive. Proposed by Claude, pending Astra: organic size tolerance 15 % preferred / 25 % provisional; creatures are never stretched; attached separate parts (teeth, claws, spines) are anatomy; quality default = 12 attempts keeping best + 1 variation; modular architecture is never auto-routed to image-to-3D.

## 2026-12-18 — Application-first development protocol (owner decision, permanent)
Claude builds the application; the application produces assets. Production tests originate from Studio or its queue/API. Standalone scripts, sandbox runs and manual Blender work are development aids, not acceptance evidence. See `Vault/Audits/2026-12-18-application-first-audit.md`.


## D-Claude-2026-12-18: playground and Unity build live in Studio-owned overlay
The Asset Testing Playground sources are kept under `tools/workforce2/unity_playground` and copied only into isolated clones; gameplay branches and shared Unity files are not modified. Baseline for the playable build is PR #6 until the owner chooses a different integration branch.

## D-Claude-2026-12-18b: optimize from measurement
Benchmark showed GPU-bound (triangles, shadows), not animation/collision. LOD is screen-size based and LOD2+ creatures do not cast shadows; further work targets shadow distance/resolution via presets. Frame rate is capped at 240 by display; do not read 4.2 ms as cost.

## D-Claude-2026-12-19: quadric decimation replaces Blender COLLAPSE in refine
Measured on the real CS-0010 TRELLIS source: Blender COLLAPSE stalled at ~22.8k tris for any target and shredded the cat; fast-simplification (MIT, quadric) hit 18k exactly and kept face/ears/legs. Vendored on the laptop at `vendor/py313` (wheel sha256 fe735bd2...), not in git; Blender collapse stays the recorded fallback (`decimator` field in refine_report). Stalls, low UV coverage are approval blockers.

## D-Claude-2026-12-19b: each LOD gets its own material in Unity
v2 refine unwraps every LOD separately, so LODn must use LODn's maps. Bridge stages per-LOD maps; PlaygroundBuilder builds one material per LOD; controller uses `lodMaterials`. Reprocessing never regenerates and never overwrites (`refined-p<N>`, `processing_history.json`).

## D-Claude-2026-12-19c: AO is a property of the source surface, transferred per LOD
Baking AO selected-to-active onto each LOD made AO depend on the LOD (the LOD and earlier LODs occlude the rays). AO is now baked once on the high poly alone (vertex AO, every other mesh hidden from rendering) and transferred to each LOD with the same bounded EMIT bake as base colour. Verified in Unity on CS-0010.

## D-Claude-2026-12-19d: decimation tolerance 10%, third-party binaries via lock file
A LOD may exceed its triangle target by at most 10% (was 25%). Python packages that run inside Blender are pinned with sha256 in `tools/workforce2/vendor.lock.json` and installed by `Install-Vendor.ps1`. Binaries are never committed. See [[Dependencies]].

## D-Claude-2026-12-19e: downstream repairs reprocess, never regenerate
`POST /api/jobs/reprocess_source` creates a pipeline job that reuses an existing generated mesh (concept/3D generation recorded as reused) and runs refine -> gate. It is the supported way to apply processing fixes to existing assets, and the acceptance path for them.
