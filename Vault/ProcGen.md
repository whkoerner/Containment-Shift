---
title: Procedural Generation
project: Containment Shift
updated: 2026-12-17
owner: Claude (claude/procgen-foundation)
---

# Procedural generation

**Long-term objective (owner directive, 2026-12-17):** Minecraft-scale *variety* through layered, deterministic, algorithmic generation, combined with R.E.P.O. / Content Warning / Lethal Company style co-op physics horror. Thousands of missions without exhausting meaningful variety. Not block visuals, not an infinite physical world. Measure variety; a huge seed space is not evidence of meaningful difference.

## Implemented (pg-0.1.0, [PR #11](https://github.com/whkoerner/Containment-Shift/pull/11), commit `f3da4bf`, draft)
Engine-free C# in `Assets/ContainmentShift/ProcGen/Core`. Full spec and results: `docs/procgen/README.md` on that branch.
- 64-bit master seed; `Derive(parent,label,index)` via FNV-1a 64 + SplitMix64; xoshiro256** RNG; hierarchy world → region(x,z) → facility → topology/layout/room/object, plus separate streams for objectives, loot, hazards, encounters, environment and events.
- Data-driven `ContentCatalog`, versioned and hashed: room archetypes, 3 facility archetypes (`pump_annex`, `research_wing`, `deep_plant`), hazards with source tags, loot, enemies.
- Pipeline: topology → grid layout (corridor insertion, pruning of optional rooms, loops, windows, stairs across floors) → interiors (clearance-preserving equipment) → gameplay data → independent validation. Max 20 attempts, then a fallback, then a reported failure.
- Canonical text manifest `CSPG 1` with hash and exact round trip. Variety metrics (graph shape and typed-topology hashes, entropy, normalised feature distance, route counts).
- Unity: `ProcGenDemo` placeholder builder and Editor tools (demo scene, seed-hash writer). **Linux CI player RAN** (run 50205700534, `90f8a9c`): 3 archetypes x 4 seeds, exit 0, 12 non-blank PNGs. Windows/Editor: NOT RUN. Screenshots are overview shots with small geometry (camera framing not tuned) and no panel text.

## Tested (plain .NET 8, cloud sandbox, not Unity)
- 19 NUnit tests pass (golden seed values match an independent Python implementation).
- 30,000 seeds (10k per archetype): 100% valid, 0 fallbacks, 0 nondeterminism in 3,000 re-checks, 0 manifest round-trip failures. p50 0.25–0.49 ms per facility.
- Distinct room-graph shapes per 10k: 8,885 / 10,000 / 9,826. Routes with 2+ choices: 67% / 85% / 37%.

## Decisions (D-011)
- Generate a manifest; the host's manifest is authoritative. Clients may regenerate and compare hashes, otherwise they fetch the manifest. Runtime state (doors, objects, hazards over time, enemies) is never inferred from the seed.
- No WFC or shape grammars yet: constrained graph embedding met the current needs. Add them only for a measured gap.
- Golden output test pins `pg-0.1.0`. Any change to a seed or generator result requires a version bump.

## Integration contract for other agents
- Read-only data for systems: `FacilityLayout` rooms (role, tags via archetype), connections (doors are candidates for `NetworkedDoor`), items (objective, loot, hazard, enemy spawn with room-local cells).
- Doors in generated facilities should become host-authoritative doors (T06) once both are in Unity; no shared file changed yet.

## Known limitations and technical debt
Rectangles on a 1 m grid; platform is metadata; navigation checked on cells, not NavMesh; hazards and enemies are placements only; few windows; FNV hash is not tamper-proof; `research_wing` averages about 2 attempts (max 19 of 20).

## Next
1. EditMode tests and the Mono hash diff are DONE in CI (20/20). The pg-0.1.0 IL2CPP hash diff also passed. The walkable pg-0.2.0 candidate has a separate fixture.
2. DONE on PR #13 (Linux CI): NGO manifest handshake in an isolated test scene; see "Multiplayer join" below.
3. Modular wall/door sockets replacing primitives; more archetypes; region-scale facility lists; typed infrastructure graphs before simulated hazards.


## Multiplayer join (implemented, PR #13; Linux CI only)
`Core/ManifestSync.cs` + `Net/ProcGenSessionSync.cs`, decision D-014. [Run 50219579613](https://github.com/whkoerner/Containment-Shift/actions/runs/50219579613) at `20379c6`: 49 PASS / 0 FAIL / 2 NOT RUN. Matching clients (all archetypes, 4 staggered players) rebuild geometry identical to the host's; diverged and generator-mismatched clients fetch and validate; incompatible, corrupted and oversized manifests are refused with nothing built. Generator output unchanged.

## Cross-backend determinism (PR #11)
IL2CPP release Linux player regenerated all 3,000 facilities of `hashes-dotnet-1000.txt` with 0 mismatches ([run 50222320963](https://github.com/whkoerner/Containment-Shift/actions/runs/50222320963) at `942adae`, 2.9 s). With the earlier Mono EditMode result this covers .NET 8, Mono and IL2CPP on Linux. Windows IL2CPP: NOT RUN.

## Walkable facility (PR #16, in progress)
`ProcGenWalkTest` checks generated facilities with Unity colliders and a CharacterController using the player prefab's values (r 0.3, step 0.3, slope 45). Findings: the overview ramp is not walkable between floors (passes only single-floor facilities, 5/36); switchback stairs raised this to 22/36 on pg-0.1.0, then generator pg-0.2.0 (stairwell doors on short walls, D-015) to 27/36 ([run 50223689266](https://github.com/whkoerner/Containment-Shift/actions/runs/50223689266); research_wing 12/12). Remaining failures are single doorways between reached and unreached rooms; the test now names the blocking colliders. pg-0.2.0 sweep: 30,000/30,000 valid, 0 fallbacks.

## Owner profile

See [[ProcGenProfile]] for the Sol-owned schema and verified defaults. The first profile commit preserves every CSPG 1 geometry hash. PR #13 owns the existing NGO ticket and manifest handshake.

## Infrastructure overlay

Version 1 binds the pump, valve, gauge, breaker and optional rack to stable room/cell port IDs. The coolant variant draws from `infrastructure/cooling-v1`; the owner profile hash is compatibility metadata and does not salt the seed. The existing 3,000 golden CSPG 1 hashes passed on `94258b0`. Equipment-ineligible layouts return an explicit status. See [[Handoffs/2026-12-17-sol-cooling-recovery]].

The 1,000-seed pump_annex sweep found 764 valid cooling mission bindings, including 405 with two verified paths. 236 reported missing equipment. The host can pick a different supported mission for those layouts. The Unity bench validates both routes on the authored fixture in [run 50222692757](https://github.com/whkoerner/Containment-Shift/actions/runs/50222692757).

## Service crossing plans and QA

Service routing v1 projects the existing typed coolant links onto candidate door and stair crossings, with a second electrical path where it can avoid the selected primary's room crossings. The versioned, engine-free sweep exports exact failure seeds, facility and mission metrics, and SVG samples. Service paths are graph-level candidates. Unity service geometry and live collision clearance still need validation. [[Handoffs/Sol-Service-Routing]]

## Experimental biome and damage state

The Excavation trial reuses the generator through an opt-in versioned catalog. It keeps the three existing biome catalogs and CSPG 1 replay behavior intact. A sparse occupancy experiment admits an authored concave overhead gantry and plenum pair that overlapping rectangular bounds reject. A separate host-owned revisioned state opens a destructible shortcut, breaks ventilation delivery and supports duct repair. Research Wing has a proposed reachable-rack and extraction binding without a coolant requirement. See [[Handoffs/Sol-WorldGen-Destruction]] for the external-tool register, measured evidence, the reported room and wall clearance limits, and the handoffs to Claude and Astra.
