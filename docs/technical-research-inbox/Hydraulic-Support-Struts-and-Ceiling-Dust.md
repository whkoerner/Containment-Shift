# Hydraulic support struts and ceiling dust
Owner-supplied experimental research; condensed, uncompiled and untested.

## HydraulicSupportStrut.cs
NGO NetworkBehaviour on carryable NetworkObject prop. Fields telescopingShaft, maxCeilingReach=6m, ceilingLayer, integrityRestored=15, strutAudio, hydraulicLockClip, strutSnapClip. NetworkVariable<bool> isDeployed=false; NetworkVariable<float> deployedHeight=1.2; private hasCreditedIntegrity.
- OnNetworkSpawn subscribes to deployment and height changes and applies current visuals.
- DeployStrutServerRpc(Vector3 floorPosition), RequireOwnership=false: if not deployed, raycast upward from floorPosition+up*.2 for maxCeilingReach. On hit unparent, position at floor, identity rotation, make Rigidbody kinematic, set deployedHeight=hit.distance+.2 and isDeployed=true. Once credited, add integrityRestored to FacilityStructuralIntegrity.currentIntegrity capped at maxIntegrity. Play lock audio ClientRpc.
- SmashStrutServerRpc(), RequireOwnership=false: if deployed, clear deployed flag, make Rigidbody dynamic, apply Random.insideUnitSphere*5+up*2 impulse. If credited, clear credit and report structural damage equal to integrityRestored. Play snap audio.
- UpdateStrutVisuals sets shaft localScale.y to height if deployed, otherwise 1.
- Intended use: carry in inventory, deploy via E/item action between floor and ceiling; monsters can destroy support.

## CeilingDustEmitter.cs
Client-side MonoBehaviour on local player or camera. dustParticles, ceilingLayer, maxCeilingCheck=8m, startIntegrityThreshold=60, maxEmissionRate=35/s. Awake caches emission module and sets rate zero.
- Update reads FacilityStructuralIntegrity.currentIntegrity; above threshold sets emission zero. Otherwise raycast upward from player position+up*.5, place emitter at hit.point-up*.1, set rate=(1-Clamp01(integrity/threshold))*maxEmissionRate. No hit means zero emission.
- Intended downward particle emitter initially 3.5m above head.

## Owner setup and polish
- Particle simulation space World so dust trails remain in environment.
- Candidate pebble collision module World, bounce .2, dampen .6, especially below 30% integrity.
- Shaft pivot at bottom Y=0 in Blender or Unity parent for upward telescoping.

## Review notes (not tested)
- Validate deployment and smash authority, sender, inventory ownership, reach, floor/ceiling normals, structural suitability, room eligibility, clearance and occupancy. Use existing grab and network parenting contracts; unrestricted RPCs are unsafe.
- Track actual credited integrity, not nominal 15: capped restoration otherwise causes excessive damage on removal. Prefer local support contributions separate from permanent structural repair; prevent repeated deploy/smash exploits and support stacking. Define whether terminal collapse can be reversed and coordinate warning/collapse timers.
- Shaft scale must account for original mesh length, base assembly height and parent scale; update authoritative collision geometry and preserve base scale. Replicate deployed pose, handle late join, despawn, pickup and round reset.
- Dust is cosmetic, owner-only; reset emission when manager disappears, normalize integrity against maximum, guard threshold zero, throttle ceiling queries and bound particles/collision cost. Pebble activation below 30% is proposed, not implemented. Use explicit masks and reduced-effects settings.
- Test varying ceiling heights, slopes, missing ceiling, contested deployment, support destruction, capped integrity, collapse cancellation policy, multiplayer and performance. Full scripts not archived verbatim; interfaces, logic, parameters and setup preserved.
