# Continuous vertical tower and depth director
Owner-supplied candidate research; condensed, uncompiled and untested.

## Architecture
Alternative to scene-per-floor solo runs: continuous vertical tower, modular decks stacked downward at Y=-floorHeight*i, stairs, ladders, broken catwalks and drop shafts. Candidate 4–6 modules: turbine deck, pipe core, collapsed catwalk, breaker room. Standard height 10m, eight total floors, entrance at top and extraction at bottom. Rotate modules in 90-degree increments only where compatible vertical connectors align; offset shafts to prevent bypassing entire tower. PipeSpawn, MobSpawn and CrateSpawn anchors. Pipe probability .75, crate probability .45. Runtime NavMesh and links between decks.

## VerticalTowerGenerator.cs
References topEntranceFloor, middleFloorPrefabs, bottomExtractionFloor, floorHeight=10, totalTowerFloors=8, fluxPipePrefabs, specialCratePrefab, NavMeshSurface. Start calls BuildTower; instantiate entrance at origin, register anchors. Intended middle deck stacking, bottom extraction, navigation build and director initialization. **Submitted BuildTower body is truncated at the for loop; missing code is not reconstructed as original.** RegisterFloorSpawns traverses children, rolls pipe/crate placements and collects mob anchors; depthIndex currently unused.

## TowerMobDirector.cs
NGO NetworkBehaviour; server-only Update. monsterPrefabs, baseSpawnInterval=22s, minSpawnInterval=6s, baseMaxMonsters=2, maxMonstersAtBottom=7, floorHeight=10m, minDistanceFromPlayer=12m, maxVerticalRange=18m. First spawn timer 5s. InitializeSpawnPoints stores anchors. Resolve solo player via NetworkPlayerHealth. Clean null monsters; depth=max(0,floor(-playerY/floorHeight)); cap=clamp(2+depth,2,7); interval=max(6,22-2.5*depth). Tick timer while below cap; select random anchor within vertical range and minimum total distance, instantiate random registered monster and Spawn(true), register generated patrol points. Actual filter does not check visibility or prioritize below-player anchors.

## Gameplay integration
Perk terminals at floors 3 and 6, three-card draft without scene reload. Candidate fall damage threshold >11m, injury and noise integration. Monsters traverse links using appropriate drop/climb animations.

## Review notes
- Preserve existing procedural generation and solo scene-per-floor alternative; use explicit mode and shared generator/director contracts.
- Use stable floor IDs and authored connector metadata rather than raw world Y alone. Validate shaft alignment, landing clearance, traversal, fall protection, objective access and extraction reachability across seeds.
- Server spawns gameplay props; isolate layout and encounter RNG. Gate AI on navigation readiness; links require correct direction, agent capability and traversal handling.
- Add actual LOS/frustum checks, reachable spawn validation, safe-zone exclusions, depth weighting, threat budget and relief phases. Clean despawned objects as well as destroyed ones. Avoid duplicate director ownership.
- Depth caps and rates are candidate balance settings; test escape feasibility and performance. Consider streaming/pooling inactive decks while preserving persistent state.
- Perk terminals need authoritative one-time draft state and safe phase; integrate existing injury/fall damage and sound systems.
- No production changes or tests; source algorithms preserved in condensed form, incomplete generator explicitly flagged.
