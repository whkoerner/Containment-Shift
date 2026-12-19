# Pipe rupture and deterministic facility generation
Owner-supplied experimental research; condensed reference, not compiled or tested. Supplied as production-ready but that status is not verified.

## ExplosivePipeRupture.cs
NGO NetworkBehaviour requiring PipeNode. Parameters maxPressureTime=6s, warningStartTime=2.5s, blastRadius=4.5m, structuralDamage=150, playerKnockbackForce=18. References shakingPipeMesh, pressureRattleLoop, explosionVfx, explosionOneShot, ruptureBoomClip. NetworkVariable<float> stressNormalized=0.
- Awake caches PipeNode and base mesh local position.
- Server Update accumulates stress when unburst pipe fill >=.99 and any adjacent valve closed; normalize timer/maxPressureTime. Detonate at threshold. Otherwise decay timer .75 seconds per second.
- Telegraph on peers: danger threshold warningStartTime/maxPressureTime; mesh jitter Random.insideUnitSphere * ((stress-.4)*.06), restore base position otherwise. Rattle loop starts/stops; pitch lerp .85 to 1.55.
- Detonation resets stress, calls DamagePipeOnServer, allocates Collider[24], OverlapSphereNonAlloc; damages DestructibleStructure by 150, kills living ragdolls with outward direction plus up*.55 times knockback force. Emits noise radius 38; ClientRpc stops rattle and plays explosion VFX/audio.
- Intended player countermeasure: open relief valve before rupture.

## ProceduralFacilityGenerator.cs
NGO NetworkBehaviour, Unity.AI.Navigation. Fields startingExtractionRoom, roomPrefabs, deadEndSealPrefab, targetRoomCount=14, destructibleWallPrefab, lootItemPrefabs, lootSpawnChancePerAnchor=.65, facilityNavMesh, aiDirector. NetworkVariable<int> layoutSeed=0; spawned room list, occupied Bounds list, hasGenerated flag.
- Server chooses seed in [100000,999999) if zero; peers subscribe to seed changes and generate once.
- GenerateFacility uses isolated System.Random(seed), starts from extraction room, queues doorway sockets. Until queue empty or target count reached, dequeue socket and attempt up to four random room modules.
- Align candidate entry socket 0 to target exit with 180-degree Y rotation; apply rotation delta then translation delta. Physics.SyncTransforms before reading bounds. Shrink candidate bounds by .3 and reject if intersects occupied bounds; accepted room adds full bounds and queues sockets 1 onward. Destroy rejected candidate. Seal failed and remaining doorways.
- StitchSystemsAndSpawnNetworkProps: find PipeAutoConnector and rebuild links on each peer; server only collects vent points, spawns registered destructible wall NetworkObjects at anchors, chooses loot at anchors with .65 probability using RNG and Spawn(true). BuildNavMesh on server and assign director ventAndDarkSpawnPoints.
- FacilityRoomModule fields: BoxCollider roomBoundsCollider; List<Transform> doorwaySockets, ventSpawnPoints, destructibleWallAnchors, lootSpawnAnchors. GetWorldBounds returns collider bounds or 8m cube fallback.
- Owner rationale: isolated RNG avoids global random state collisions; retry loop reduces premature dead ends; server-spawned anchors avoid nested network prefab issues.

## Review notes (not tested)
- Fill and adjacent closed valve are not quantitative pressure or downstream direction. Reuse existing coolant solver, actual relief routing and pressure thresholds. Warning interval is 3.5s with supplied defaults.
- Cosmetic jitter still uses UnityEngine.Random; isolate presentation RNG if needed. OverlapSphereNonAlloc still allocates the array per detonation and truncates beyond 24 hits; reuse buffer, detect overflow and deduplicate victims/structures. Validate occlusion and damage through trusted server APIs, not unrestricted RPCs. Reset stress on repair and handle late join, lifecycle and bounded replication.
- Seed alone does not guarantee cross-platform deterministic geometry; use stable prefab/socket IDs, canonical ordering, quantized placement, versioned RNG and layout hashes or authoritative manifest. Separate layout and loot RNG streams. Avoid physics-dependent client generation where possible.
- Validate empty prefab/socket lists, null anchors, bounds and target count; AABB shrink is not robust collision/traversal validation. Rejected objects are destroyed deferred; avoid their registration or collider effects. Do not claim target count or connectivity guaranteed.
- Network props require registered prefabs and stable anchor IDs. Avoid spawning before clients have layout ready. Pipe topology should be authoritative, rebuilt after relevant props spawn; do not let client connector mutate authoritative graph. Sample does not explicitly spawn valves.
- Gate director and gameplay on generation, navigation and network readiness; handle regeneration, scene reset, late join and cleanup. Test many seeds, room overlap, traversal, socket compatibility, layout hashes, network prop placement and performance.
- Coordinate with existing procedural generation and coolant implementations rather than replacing them. Full scripts not archived verbatim; parameters, interfaces and logic preserved as condensed notes.
