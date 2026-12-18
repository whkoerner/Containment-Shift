# Procedural generation foundation (pg-0.2.0)

Status, 2026-12-17: **implemented and tested in plain .NET; nothing has been run inside Unity yet.**
Long-term goal (owner directive): Minecraft-scale *variety* through layered, deterministic generation, combined with
co-op physics horror. This foundation covers bounded facilities; worlds, streaming and real geometry come later.

| Area | State |
|---|---|
| 64-bit master seed, hierarchical derivation, stable hash + RNG | Implemented, golden-tested, cross-checked against an independent Python implementation |
| Logical topology (spine, branches, stairs, landmarks, objective reserve) | Implemented, tested |
| Grid embedding, corridors, doors, loops, observation windows, multi-floor stairs | Implemented, tested |
| Room interiors (size, ceiling, columns, partition, platform, equipment with clearance) | Implemented, tested |
| Gameplay layer (objectives, loot, source-tagged hazards, enemy spawns, power/lighting, dynamic events) | Data only, tested; no gameplay systems consume it yet |
| Validation (overlap, doors on walls, stairs, connectivity, objective/extraction reachability, interior navigation, hazard sources, termination) | Implemented; mutation-checked |
| Canonical manifest, hash, exact round trip | Implemented, tested |
| Variety metrics and sweep report | Implemented; 30,000-seed sweep below |
| Unity demo scene and Editor tools | Written, compile-checked against API stubs only. **NOT RUN in Unity** |
| Networking (host seed/manifest handshake) | Contract written below; **not implemented** |
| World/region scale, streaming, persistence of changes | Seed hierarchy supports it; **not implemented** |

## Layout

- `Assets/ContainmentShift/ProcGen/Core` (`ContainmentShift.ProcGen`, no engine references): `Seeds.cs`, `Content.cs`, `DefaultCatalog.cs`, `Layout.cs`, `Generator.cs`, `Validation.cs`, `Manifest.cs`, `Metrics.cs`.
- `.../ProcGen/Unity` (`ContainmentShift.ProcGen.Unity`): `ProcGenDemo` builds placeholder geometry with an on-screen seed panel.
- `.../ProcGen/Editor`: menu items to create `Assets/ContainmentShift/Scenes/ProcGen_Demo.unity` and to write a seed-hash file; batch entry `ContainmentShift.ProcGen.EditorTools.ProcGenEditorTools.WriteHashesBatch`.
- `.../ProcGen/Tests`: 19 EditMode tests (`UNITY_INCLUDE_TESTS`).
- `tools/procgen`: .NET sweep (`dotnet run -c Release -- <seedsPerArchetype> <masterSeed> <report.md|-> [hashes.txt]`) and `tools/procgen/tests` (runs the same NUnit tests without Unity).

Nothing in Annex, the door, session controls, the player prefab or build settings is touched.

## Seed specification (changing any of this changes every world: bump the generator version)

- `LabelHash(label)` = FNV-1a 64 over UTF-8 (offset `0xcbf29ce484222325`, prime `0x100000001b3`).
- `Mix64` = SplitMix64 finaliser. `Derive(parent, label, index) = Mix64(parent ^ Mix64(LabelHash(label) + Mix64(index ^ 0x9E3779B97F4A7C15)))`.
- RNG: xoshiro256**, state from SplitMix64 of the seed; bounded ints by Lemire's unbiased method; doubles from the top 53 bits.
- Hierarchy (`SeedTree`): world → `campaign(i)`, `region(x,z)` (zig-zag packed coordinates) → `facility(i)` → `topology(attempt)`, `layout(attempt)`, `room(id)` → `object(i)`; facility streams `objectives`, `loot`, `hazards`, `encounters`, `environment`, `events`.
- A child depends only on its parent, label and index, so adding a sibling never changes existing children. Tests prove that new loot or hazard content leaves rooms, doors and objectives byte-identical.
- Master seeds: decimal, `0x` hex, or any text (hashed). Full 64-bit range.
- No `System.Random`, `UnityEngine.Random`, `GetHashCode` or iteration over unordered collections in generation.

## Generator pipeline (`FacilityGenerator.Generate`)

1. **Topology** (stream `topology(attempt)`): floors (count and direction from the facility archetype); per floor a main spine from the entry (or the stair arrival) with weighted room types; extraction at the end of a chosen floor; stairs to the next floor; branches of bounded depth; then a landmark minimum and an objective-capable reserve (both made unprunable).
2. **Layout** (stream `layout(attempt)`): each room is attached to its parent on a shared wall with at least door width plus margins of overlap. With probability `Compactness` it picks, among several fitting spots, the one touching the most rooms. If nothing fits it inserts a corridor; optional rooms that still do not fit are pruned (counted). Stairwells repeat their shaft on the next floor. Then loops open between adjacent unconnected rooms (`LoopChance`) and windows open from observation rooms into landmarks.
3. **Interiors** (stream `room(id)`): ceiling, column grid, one partition with a gap, elevated platform, equipment against walls or free-standing. Door clearance (2 m) is protected; every placement keeps doors and all equipment access cells mutually reachable or is undone.
4. **Gameplay** (separate streams): objectives on objective-capable rooms weighted by depth (attached to objective-candidate equipment or a placed terminal), loot on reachable free cells, hazards only where the room has a matching source tag, enemy spawns at least N rooms from the entry, power/lighting/temperature, 1–3 dynamic events tied to tagged rooms.
5. **Validation**: `LayoutValidator` re-checks the finished layout from scratch. Failure rejects the attempt. Up to 20 attempts, then one conservative fallback attempt (minimum floors and spine, no branches or loops), then a reported failure. Never an endless loop.

Units: 1 grid cell = 1 m; ceilings in decimetres; doors 2 m (3 m between big rooms).

## Content is data

`ContentCatalog` holds room archetypes (size ranges, roles, tags, equipment with sizes and counts), facility archetypes (floors, spine, branching, loops, compactness, objective and enemy counts, weights per room type), hazards (with required source tags), loot and enemies. `Validate()` reports authoring errors. The catalog is versioned and hashed into every manifest. A new room archetype added only to the catalog appears in generated facilities (test `NewRoomArchetypeJoinsTheEcosystemWithoutGeneratorChanges`).

## Multiplayer contract (proposed; not implemented, NGO per D-007)

1. Host chooses the master seed, the facility path (region, index, archetype) and generates. The host's manifest is authoritative.
2. Host sends `{generatorVersion, catalogVersion, catalogHash, archetype, facilitySeed, manifestHash, manifestLength}` before the scene loads.
3. A client with matching versions regenerates and compares the hash and length. On any mismatch, or if versions differ, it requests the manifest text (about 5–20 KB, chunked over a reliable message) and builds from `Manifest.Parse`, then validates it.
4. Static geometry only. Doors, held objects, hazards over time, enemies and events are host-authoritative runtime state (D-008) and are never assumed to stay in sync from the seed.
5. Late joiners receive the same header (or manifest) plus current runtime state.

## Measured results (plain .NET 8, Linux sandbox; not Unity, not the target PC)

30,000 seeds (10,000 per facility archetype, master seed 1). Full report: [SWEEP_10000.md](SWEEP_10000.md).

| | pump_annex | research_wing | deep_plant |
|---|---|---|---|
| valid / fallback / failed | 10000 / 0 / 0 | 10000 / 0 / 0 | 10000 / 0 / 0 |
| generation ms p50 / p95 / max | 0.25 / 0.60 / 49 | 0.49 / 0.84 / 53 | 0.33 / 0.53 / 56 |
| attempts mean / max | 1.24 / 6 | 2.06 / 19 | 1.28 / 7 |
| distinct room-graph shapes | 8,885 | 10,000 | 9,826 |
| distinct typed topologies | 9,994 | 10,000 | 10,000 |
| 2+ entry→extraction routes | 67% | 85% | 37% |
| mean pairwise feature distance | 0.20 | 0.18 | 0.17 |
| near-duplicates (<0.01) | 0% | 0% | 0% |

Determinism re-checks (1,000 per archetype) and manifest round trips: 0 mismatches. Maximum times are first-call JIT outliers.
`hashes-dotnet-1000.txt` lists the manifest hash for the first 1,000 seeds per archetype; the Unity Editor tool writes the same format, so a diff proves cross-runtime determinism. **Unity comparison NOT RUN.**

### What these numbers do and do not show

- Distinct graphs and hashes prove the seeds do not collapse onto a few layouts. They do **not** prove players experience 10,000 different missions. With one placeholder catalog, many layouts are "a spine of rooms with branches" at different sizes.
- The mean pairwise distance of about 0.2 (on a 0–1 normalised feature scale) and the median nearest neighbour of about 0.06 mean layouts differ, but neighbours in a sample are fairly close. Real variety will come from more facility archetypes, room archetypes and gameplay systems that react to the data, which is the intended growth path.
- `research_wing` needs about 2 attempts on average (up to 19). It is the closest to the bound; widen its footprint or reduce branching if fallbacks start appearing.
- `deep_plant` has the fewest route choices (37%). Raise its `LoopChance`/`Compactness` if playtests want more flanking routes.

## Known limitations

- Rectangular rooms on a 1 m grid; no irregular shapes, ramps between rooms, mezzanines spanning floors, or shape grammars yet. WFC is not used: no need was shown.
- The platform is metadata only (no access ladder validated). Stair geometry in the demo is a single ramp.
- Navigation clearance is checked on the cell grid (1 m player, 2 m doors), not with a Unity NavMesh.
- Hazards, enemies and events are placements, not systems.
- Windows are rare with the current catalog (observation rooms seldom touch landmarks).
- FNV-1a 64 manifest hashes detect accidental divergence, not tampering.

## Next steps

1. Run the 19 EditMode tests in Unity, create the demo scene, look at 20 seeds, and diff `WriteHashes` against `hashes-dotnet-1000.txt` (Mono, then IL2CPP).
2. Implement the manifest handshake as a small NGO component in a test scene (coordinate with the networking owner).
3. Replace placeholder primitives with snap-together modules (sockets per wall cell); keep the manifest as the contract.
4. More facility and room archetypes; then region-scale generation (`SeedTree.Region`) with on-demand facility lists.
5. Typed infrastructure graphs (power, coolant, vents) per `docs/architecture/PROCEDURAL_GENERATION.md` before hazards become simulated.

## Version history and compatibility

- **pg-0.2.0** (2026-12-17): stairwell doors only on the stairwell's short walls, so the walkable switchback stairs (two flights, a landing and an opening in the slab above, built by `ProcGenDemo` in Switchback style) are never blocked. Every facility changes: saved pg-0.1.0 seeds build different layouts. Golden hash, `hashes-dotnet-1000.txt` and `SWEEP_10000.md` regenerated (30,000 / 30,000 valid, 0 fallbacks; research_wing mean attempts 2.06 → 2.13). Clients running pg-0.1.0 fetch the host's manifest instead of regenerating (see the manifest join protocol), so mixed versions stay playable as long as the content catalog matches.
- **pg-0.1.0**: first foundation.
