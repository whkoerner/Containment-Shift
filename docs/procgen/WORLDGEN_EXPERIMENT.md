# P01-M04-T03 follow-on · Excavation and destructible shortcuts

Owner Sol. Source base [PR #27 at a7e5e75](https://github.com/whkoerner/Containment-Shift/commit/a7e5e75a1edb7c878916e1b1b605de066f8fdeb9). Vault base [PR #28 at 09f09d3](https://github.com/whkoerner/Containment-Shift/commit/09f09d35cbde7aa6c2d42dbf8d3f656889768d08).

The verified creative sources are the [engineering shift handoff](https://github.com/whkoerner/Containment-Shift/blob/f972dbcf5cf177c9db20c4e3b07f2d3ac3218df5/docs/design/ENGINEERING_SHIFTS.md), the owner ProcGen profile in this project, and the coordination vault. The separately named comprehensive creative bible and Studio technology research PDF were unavailable during source recovery. The Excavation and Research data-recovery contract are experiments awaiting creative approval. The slice uses three levels descending from a mine access station, a tall drill chamber recognizable by a gantry, and damage with an observable route or service consequence.

## Evidence

| Gate | Result |
|---|---|
| .NET 8.0.419 / NUnit 3.14 | 40 passed, including 5 new fixtures and the committed golden hash fixture. A read-only source overlay on Astra #26 at ad27bde passed 46/46. |
| Historical default sweep | 30,000/30,000 valid. Zero fallbacks, replay errors or round-trip mismatches. PR #27 and candidate sweep files matched byte for byte at digest `941021435675e54c6897209c2962535112a053682ec3f20ea2409fb0899259ce`. All 16,767 coolant-capable facilities retained their service plans. |
| Experimental Excavation sweep | 1,000/1,000 valid, 1,000 distinct typed topologies, no fallbacks, sampled replay errors or round-trip errors. 921 support the demonstration scenario. 888 of those ventilation graphs cross at least one floor. The 79 ineligible seeds are listed for replay. |
| Blender 4.3.2 | Closed intact panel and four closed triangular-prism shards exported as GLB. Total shard volume matched the intact panel in the run. Original authored geometry and stock Blender exporter. |
| Integration | Integrated with the existing offline harness. Unity compilation, Unity prefab and collider acceptance, multiplayer, installed Studio integration and production readiness require separate evidence. |

## Comparable placement experiment

The existing rectangular overlap primitive (`GridRect.Overlaps`) was used with a vertical interval for the conservative baseline. The second approach uses occupied metre cubes, inspired by DMDungeonGenerator's authored masks and implemented independently. Both methods were given the same two authored volumes and ceiling constraints for each chamber. One module has a deliberately concave footprint. This isolates a capability gap and biases acceptance toward occupancy by construction. It is not a whole-generator speed or quality comparison.

| On 5,497 pairs, 20 passes after warm-up | Accepted pairs | Total time | Managed allocations |
|---|---:|---:|---:|
| Rectangle bounds and vertical interval | 0 | 202 ms | 37.8 MB |
| Sparse voxel occupancy | 5,497 | 206 ms | 152.2 MB |

Timings and allocations are single-process Release observations. The extra allocation favors using occupancy selectively around landmarks. Excavation generation was 0.66 ms median and 1.73 ms p95 in this run. The two catalog-driven landmark variants rotate from a stage-local seed. The benchmark recorded 72 distinct occupied gantry placements across positions, orientations and spans. It provides no evidence of player-perceived variety or physical passage.

## Replay and review

- [Excavation seed 1 map](worldgen-qa/excavation-demo.svg) and [state trace](worldgen-qa/excavation-demo.json). The crew can reach all rooms with the inspection panel intact. Breaking it opens a direct room edge between 18 and 25. Breaking the duct disables ventilation delivery, and repairing it restores delivery while the opened shortcut remains. The route from the fan to the lift is seven crossings across two levels. Four crossings have a screened overhead wall-mount candidate, two reserve stair approaches, and one needs a riser.
- [Excavation seed 2 map](worldgen-qa/excavation-seed-2.svg) and [state trace](worldgen-qa/excavation-seed-2.json). The second replay exercises different generated rooms, a different panel and a different ventilation route.
- [Benchmark JSON](worldgen-qa/excavation-benchmark.json) and [panel inspection](worldgen-qa/inspection_panel.json).

Run from the root with .NET 8 and the project's existing NUnit DLL. Use a new output directory for each machine or candidate.

```bash
mkdir -p /tmp/cs-worldgen
dotnet run --project tools/procgen/tests -c Release -p:NUnitDll=/path/to/nunit.framework.dll
dotnet run --project tools/procgen -c Release -- 10000 1 /tmp/cs-worldgen/default.md /tmp/cs-worldgen/default.hash /tmp/cs-worldgen/service.json
dotnet run --project tools/procgen -c Release -- --world-benchmark 1000 /tmp/cs-worldgen/benchmark.json
dotnet run --project tools/procgen -c Release -- --world-demo 1 /tmp/cs-worldgen/excavation.json
blender -b -t 2 --python-exit-code 1 --python tools/procgen/prefracture_panel.py -- /tmp/cs-worldgen/panel
```

The demo command exits with an explicit diagnostic when optional scenario equipment or an eligible shortcut is absent. Read the benchmark's `withoutScenario` set independently of generation failures. The report includes the biome, catalog and generator identities, exact facility seed and manifest hash.

## Contracts and next acceptance gates

- **World and layout.** `WorldBiomeRegistry` binds stable IDs and versions to catalog factories. Existing archetypes still use the same default catalog. Excavation has its own opt-in catalog. Another facility can supply a catalog without changing the registry or generator. Authored geometry bounds and cell occupancy are integer metres relative to the floor. The overhead masks describe construction volumes only. Current room footprints remain rectangular. Freeform host room boundaries, open-to-below playable chambers, authored sockets, environmental variants and asset authoring adapters need separate versioned work.
- **Logical damage.** Build `FacilityDamagePlan` from a validated manifest. A stable door ID matches the existing door socket convention. The gate opens one optional edge, and ventilation has its own component ID and service path. Base geometry remains immutable. Damage commands are expected-revision updates on the host. Clients need the compatible manifest hash, schema, component IDs and the last full revisioned state at join. Interaction checks, physics, NavMesh, NGO replication, snapshot recovery and reconnect stay with Astra.
- **Infrastructure.** The overhead wall-mount screen checks a 0.4 m fitting envelope over the 2.2 m opening with a frame margin, slab margin, room bounds and clear edge cells. Stair risers, platform rooms and stair approaches require authored clearance. The reported crossings preserve wall orientation and opening coordinates. Full 3D paths, hanger geometry, door swing, stair headroom, equipment access and actual capsule clearance require the Unity validation gate.
- **Equipment ports.** Proposed adapter values are stable asset port ID, service type, asset-local metre position, normalized outward direction, fitting envelope and reserved maintenance bounds. Snap the resolved port to a room socket through the asset transform and key the runtime binding by manifest room/equipment ID and port ID. Cross-layer connections require explicit endpoints on both layer IDs. Grid-cell binding identifies the station while port position remains asset-specific.
- **Claude.** Produce one compatible intact panel and pre-authored damage variant using the GLB example as a shape and export reference. Preserve the project's floor origin and Unity import axes, confirm intact collider dimensions, and cap cosmetic debris at four convex shards for the experiment. Validate support or mounting separately. Use the existing Studio application to invoke the trusted report/export commands. The attachment should carry the tool version, exit status, manifest identity, output artifacts and Unity import/check results.
- **Astra.** Replace the blocking layer at the chosen door socket only after the host accepts a revision. A capsule test should verify the alternate route before breaking and direct traversal after breaking. Add a localized nav update in the consuming runtime. Apply ventilation availability to a readable equipment indicator first. Confirm a reconnect reproduces both the collider and service result. Research Wing's proposed data-recovery binding selects reachable racks and checks the extraction room. It reports missing equipment and blocked endpoints independently of coolant eligibility. The mission's actual interactions, failure rules and rewards need gameplay validation.
- **Layering.** Keep the world/biome choice, architectural volumes, layout manifest, construction, infrastructure and runtime state versioned at their own boundaries. Story, creatures, cross-layer incidents and structural dependency propagation can consume those contracts when an authored playable case needs them.

Rollback is leaving the isolated candidate branch. This spike adds zero required packages.
