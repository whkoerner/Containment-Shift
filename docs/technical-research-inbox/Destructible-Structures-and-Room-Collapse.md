# Destructible structures and room collapse
Owner-supplied experimental research; condensed reference, uncompiled and untested.

## Blender preparation
Cell Fracture candidate: 15–30 chunks, Source Limit 25, Noise .4. Export intact mesh and initially disabled fractured group; assign interior fracture materials (cracked concrete, exposed rebar, rusted metal). Verify add-on availability and licensing for installed Blender. Prefer pre-fractured assets to runtime networked boolean slicing.

## DestructibleStructure.cs
NGO NetworkBehaviour. Fields intactObject (collider and NavMeshObstacle), fracturedDebrisGroup, maxHealth=100, explosionForce=450, explosionRadius=3.5, debrisLifetime=12, dustBurstParticles, collapseAudio, smashClip. NetworkVariable<float> currentHealth=100 and NetworkVariable<bool> isDestroyed=false.
- OnNetworkSpawn initializes server health, subscribes to destruction changes and applies existing destroyed state.
- DamageStructureServerRpc(float damage, Vector3 hitPoint), RequireOwnership=false, subtracts damage; at <=0 sets destroyed and broadcasts TriggerBlastClientRpc(hitPoint).
- BreakStructureLocally disables intact object, activates fractured group if inactive, makes child rigidbodies dynamic, applies AddExplosionForce(explosionForce, blastOrigin, explosionRadius,.4), destroys debris group after lifetime, plays dust and sound.
- Intended architecture: single authoritative structural state; cosmetic client debris rather than networking every chunk.

## RoomCollapseTrigger.cs
NGO NetworkBehaviour with ceilingAndWallPanels, roomLightsToFlickerAndBreak, pipesToBurst, delayBetweenCollapses=.25, fallingDebrisKillZone, private _collapsing.
- TriggerRoomCollapseServerRpc(), RequireOwnership=false, guards duplicate trigger and starts coroutine.
- Burst each pipe via DamagePipeOnServer; BreakRoomLightsClientRpc disables lights; iterate intact panels, call DamageStructureServerRpc(9999, panel.position+Vector3.up*.5), wait .25s between panels.
- Proposed triggers: pipe overpressure, timer, apex monster roar. Hazard collider intended for player damage/ragdoll but unused in example.

## Owner integration notes
- Intact wall uses carving NavMeshObstacle; remove obstacle when breached.
- Dedicated Debris layer; proposed collision with floor/player, not monster/ragdoll.
- Chasing monsters can damage weak drywall or vent panels when blocked.
- Connect structural collapse with pipe leaks, lighting failures, dust, sound and facility traversal.

## Review notes (not tested)
- Unrestricted damage/collapse RPCs are unsafe: use trusted server damage and validated interaction events, finite bounded damage and hit positions.
- Separate authoritative collider/navigation changes from cosmetic effects. NetworkVariable callback plus ClientRpc can double-trigger sound/dust and apply wrong blast origin; use idempotent persistent state and distinct transient effects. Late join should not replay old destruction.
- Identical explosion forces do not guarantee deterministic Unity physics across clients. Cosmetic debris must not affect authoritative player movement; use nonblocking visuals or a small server-authoritative gameplay rubble subset.
- Removing a carving obstacle only restores existing baked navigable area, not a hole through geometry excluded from the bake. Validate pre-baked walkable breach, links or runtime NavMesh updates and path recalculation.
- Replicate persistent room light/collapse state; server must apply gameplay effects even headless. Implement actual hazard damage through existing player damage contract, with telegraphing and safe escape routes.
- Pool debris and bound active rigidbodies, particles and audio; handle scene reset, cancellation, structural dependencies and procedural connectivity. Avoid accidentally blocking required objectives or escape paths.
- Integrate existing procedural facility, coolant, door, AI and networking contracts. Test late join, dedicated server, simultaneous damage, repeated collapse, navigation, performance and multiplayer collision consistency.
- Full scripts not archived verbatim; interfaces, logic, parameters and setup preserved as condensed notes.
