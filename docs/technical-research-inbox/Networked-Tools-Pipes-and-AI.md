# Networked tools, pipes and AI
Owner-supplied experimental research; condensed, uncompiled and untested.

## NGO setup
NetworkManager with UnityTransport; register dynamically spawned player, monster and socket prefabs. Keep cosmetic fractured rubble non-networked. Server owns pressure, AI and gameplay pickups; clients present replicated state and transient effects.

## NetworkFluxDrill.cs
NetworkBehaviour; socketMount, attachedSocketVisual, droppedSocketNetworkPrefab, currentSocketSize="14mm", spinSpeed=720 degrees/s, drillRange=2.5m, boltLayer. NetworkVariable<bool> hasSocketAttached=true.
OnNetworkSpawn binds owner Camera.main and subscribes to attachment changes. Owner holds left click to spin local Z and raycast viewport center. Calls NetworkPipeBolt.RequestTightenServerRpc(Time.deltaTime,currentSocketSize,NetworkObjectId). ServerPopOffSocket validates server and attached state, clears flag, instantiates network socket at mount pose, Spawn(true), applies Rigidbody impulse (blastDirection+up*.5)*6.

## NetworkFluxPipe.cs
NetworkBehaviour; intactPipeVisual, localFracturedPipePrefab, pressureBuildRate=10/s, blastRadius=5m; private NetworkVariable<float> netPressure=0; totalBolts=4, securedBolts=0, isRuptured=false. Server Update increases pressure by rate*(1-securedBolts/totalBolts)*deltaTime when loose; at 100 triggers rupture. ServerOnBoltSecured increments count. Rupture overlaps nearby colliders, resolves drills and calls ServerPopOffSocket with outward direction. ShatterPipeClientRpc hides intact visual, instantiates local rubble and emits SoundEmitter.EmitSound(position,35,3).

## AI and synchronization
Convert HorrorMonsterAI to NetworkBehaviour; guard Update and OnHearSound with IsServer. NetworkObject and NetworkTransform on monsters. Gameplay sockets/wrenches use network object, transform and authoritative rigidbody simulation; pipes/doors use persistent state; rubble local only.

## Review notes
- NetworkPipeBolt implementation is referenced but not supplied. Never trust client deltaTime, socket size or drill ID; validate sender, equipped tool, reach, LOS and server-timed progress. Avoid per-frame RPCs; use start/stop intent and bounded ticks.
- Replicate socket size and attachment state, apply initial state on spawn, unsubscribe callbacks. Preserve actual socket identity and condition through atomic inventory transactions. Configure NetworkRigidbody or equivalent authoritative physics.
- Rupture flag is not replicated; late joiners miss ClientRpc. Separate persistent authoritative collision/rupture state from transient rubble effects. Dedicated server must disable intact collision independently of ClientRpc. Emit gameplay sound on server, not client RPC.
- Derive secured count from unique bolt states, handle loosening and pressure relief. Integrate existing coolant/flux solver rather than duplicate it. Bound pressure replication and deduplicate blast targets.
- Disable client NavMeshAgent and guard AI initialization, subscriptions and all decision paths, not only Update. Use existing entity authority and movement contracts.
- Local debris must not affect authoritative collisions; pool and bound visual effects. No guarantee of lag-free operation; benchmark bandwidth, physics and frame times.
- Test dedicated server, host/client, late join, contested repairs, socket recovery, rupture, navigation and round reset. Full scripts not archived verbatim; interfaces, logic and parameters preserved. No production changes or tests.
