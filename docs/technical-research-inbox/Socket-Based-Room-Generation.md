# Socket-based room generation
Owner-supplied experimental research; condensed, uncompiled and untested.

## Modular room preparation
Build 5–10 authored modules: straight hallway, T-junction, boiler bay, generator bay, dead end. Standardize doorway floor height Y=0 for same-level connections. Connector empties face outward along local +Z. PipeSpawn and LootSpawn markers designate infrastructure and equipment positions; PatrolPoint markers (1–2 per room) designate navigation targets. Root BoxCollider trigger on RoomBounds layer approximates occupied volume.

## FacilityGenerator.cs
MonoBehaviour with startRoomPrefab, roomPrefabs, deadEndWallPrefab, maxRooms=15; fluxPipePrefabs, socketLootPrefabs, pipeSpawnChance=.65, lootSpawnChance=.4; NavMeshSurface and roomBoundsLayer. Lists openConnectors and spawnedRooms.
- Start calls GenerateFacility. Instantiate entrance at origin, collect connectors, randomly select open connector until max rooms or frontier exhausted.
- TrySpawnRoomAt chooses random prefab and entry connector; align entry rotation to LookRotation(-target.forward,up) using rotation delta, translate to matching position. Physics.SyncTransforms before overlap check.
- IsOverlapping uses root BoxCollider, world center TransformPoint(bounds.center), half extents Scale(bounds.size,lossyScale)*.45, room rotation and Physics.OverlapBox on bounds layer; ignore own root collider.
- Reject overlapping room and cap target doorway; accept valid room and register remaining connectors. Seal remaining frontier with dead-end walls.
- PopulateGameplayObjects traverses room transforms; PipeSpawn rolls .65 and instantiates random flux pipe parented to room; LootSpawn rolls .4 and instantiates random socket loot.
- BuildNavMesh after population. GetRoomConnectors finds child transforms named Connector.

## Monster patrol registration
FindGeneratedPatrolPoints helper finds objects tagged PatrolPoint, fills patrolPoints array and calls GoToNextPatrolPoint after navigation build.

## Review and integration notes
- This is a local prototype, not verified multiplayer generation. Do not adopt proposed global Random.InitState: earlier research specifies isolated versioned RNG streams, stable ordering, authoritative layout manifest/hash, and server-spawned gameplay props. Keep loot/encounter policy independent.
- Extend existing Containment Shift procedural generator rather than introduce competing FacilityGenerator. Preserve multilevel generation; Y=0 is a module-local convention, not a global restriction.
- Validate compatible socket dimensions, orientation, type, floor alignment, clearance and traversal. Prefer stable socket IDs over names/tags alone. Explicitly include trigger bounds in overlap queries; ignore all candidate-owned colliders. Shrinking bounds by 10% may permit actual overlaps.
- Retry alternate modules/connectors before capping; missing connectors currently leave uncapped exits. Guard null/empty prefab lists, rejected objects awaiting deferred destruction, repeated generation and cleanup.
- Random pipe placement does not establish connected, solvable flux topology; validate routing, objectives, repair access and extraction reachability. Use stable typed spawn anchors and registered network prefabs.
- Build navigation only after geometry and authoritative collision are ready; gate AI startup and register reachable patrol points by sector rather than global tag search.
- Candidate Asset Studio contract: room bounds, typed doorway sockets, pipe/loot/patrol anchors, modular dimensions and automatic traversal fixtures.
- Test many seeds, overlap, doorway clearance, multilevel routes, layout hashes, late join, navigation and generation performance. Full scripts not archived verbatim; algorithms, parameters and setup preserved. No production changes or tests.
