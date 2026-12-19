# Priority sound bus and monster investigation AI
Owner-supplied experimental research; condensed, uncompiled and untested.

## SoundEmitter.cs
Static event Action<Vector3,float,int> OnSoundEmitted; EmitSound(position,radius,priority=1) invokes subscribers. Centralized gameplay noise bus.
## Tool integrations
- FluxDrill: emit at most every .5s using nextNoiseTime, configured noiseRadius (previous reference 15m), priority 1.
- FluxPipe.TriggerDisaster: radius 35m, priority 3.
- SocketPickup.OnCollisionEnter: relativeVelocity magnitude >2.5m/s emits radius 12m, priority 2.
## HorrorMonsterAI.cs
MonoBehaviour requiring NavMeshAgent. States Patrol, InvestigateSound, Chase. Patrol points, patrolSpeed=2.5; hearingMultiplier=1, investigateSpeed=4.5, investigateWaitTime=4s; sightRange=12m, fieldOfView=110 degrees, chaseSpeed=6.5; playerLayer, obstacleLayer.
Awake caches agent; OnEnable/OnDisable subscribe/unsubscribe sound event; Start selects patrol point. Update checks vision then dispatches state.
- Hearing ignores sounds during chase. If distance <= radius*hearingMultiplier and priority >= current priority, investigate origin, reset wait timer and set speed.
- Vision uses OverlapSphere player layer, half-FOV angle and obstacle raycast from position+up; selects visible target and enters chase.
- Patrol advances cyclic waypoint index when path ready and remaining distance <.5m.
- Investigation at remaining distance <1m rotates 60 degrees/s, waits 4s, clears priority and resumes patrol.
- Chase updates destination to target position, abandons beyond 1.5*sightRange; missing target returns to patrol.
## Setup
NavMeshSurface on facility floors; bake or integrate procedural navigation. Four to six waypoint markers at intersections; explicit player and obstacle layers.
## Review notes
- Reconcile with earlier SoundEmitter.EmitNoise and OnNoiseEmitted contracts; extend a single authoritative event bus with priority metadata rather than duplicate classes.
- Supplied AI is local MonoBehaviour, not multiplayer-authoritative. Emit validated server events and run AI on server; replicate state and presentation. Deduplicate collision noise and rate-limit sources.
- Sound bus avoids repeated hearing overlap queries but vision still allocates each frame; use bounded sensor ticks, spatial indexing and reusable buffers where appropriate.
- Model acoustic attenuation through rooms, doors and vents; validate reachable sound targets. Priority needs expiration and distance/recency weighting to prevent stale high-priority events blocking investigation.
- Chase currently knows target location through walls until distance threshold; use last-known position, memory timeout and search. Resolve living player roots, consistent ray origins, NavMesh readiness and path failures. Coordinate rotation with agent and stun/attack states.
- Test competing sounds, occlusion, unreachable targets, lost sight, procedural waypoints, dedicated server, scene cleanup and performance. Full scripts not archived verbatim; interfaces, algorithms and parameters preserved. No production changes or tests.
