# Physical facility supply crates
Owner-supplied candidate gameplay research; uncompiled and untested.

## Design
Physical crates opened with drill or wrench over 3–4 seconds, creating metallic noise and risk of attracting entities. Rewards include sockets, batteries, pipe patches and spare tools; possible fictional shock traps, alarms or socket detachment events. Optional hub surplus vendor uses earned in-game currency for cosmetics or mystery toolboxes. Avoid real-money randomized purchases and paid stat advantages. Community sentiment claims in submission are not independently verified.

## FacilitySupplyCrate.cs
NGO NetworkBehaviour; crateLidPivot, itemSpawnPoint, possibleLootPrefabs array, private NetworkVariable<bool> isOpened=false.
- OnNetworkSpawn subscribes to opened state changes and calls AnimateLidOpen when true.
- RequestOpenCrateServerRpc(), RequireOwnership=false, guards opened flag, sets true, chooses random prefab uniformly, instantiates at itemSpawnPoint, calls NetworkObject.Spawn(true), applies upward Rigidbody impulse 3.5.
- AnimateLidOpen sets local rotation Euler(-110,0,0).
- NotifyNoiseClientRpc calls SoundEmitter.EmitSound(position,20m,priority 2).

## Review notes
- Weighted loot, opening duration, tool requirements and traps are proposed, not implemented. Use server-timed validated interactions, atomic opening and registered loot prefabs.
- Emit gameplay noise on server, not client RPC; separate audible presentation. Apply persistent lid state on initial spawn for late joiners and unsubscribe callbacks.
- Preserve authored hinge rest pose and animate relative rotation; validate spawn clearance and authoritative item physics.
- Use independent recorded loot RNG, configurable weights and bounded trap frequency. Ensure required mission tools remain obtainable without relying on random crates.
- Integrate existing inventory, economy, sound bus and procedural spawn anchors. Candidate Studio assets include hinged crate lid, fasteners, interior geometry and loot socket metadata.
- Full script not archived verbatim; interfaces, behavior and design preserved. No production changes or tests.
