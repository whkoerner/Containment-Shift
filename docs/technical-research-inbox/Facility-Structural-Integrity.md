# Facility structural integrity
Owner-supplied experimental research; condensed, uncompiled and untested.

## FacilityStructuralIntegrity.cs
Server-authoritative NGO NetworkBehaviour singleton. maxIntegrity=100, wallBreakPenalty=4.5, pillarBreakPenalty=12, pipeBurstPenalty=3; warningThreshold=60, criticalThreshold=30, criticalCollapseInterval=18s. References collapsibleRooms, sectorBreakers, globalFacilityAudio, steelGroanClip, collapseSirenClip. NetworkVariable<float> currentIntegrity=100.
- OnNetworkSpawn initializes server integrity and discovers RoomCollapseTrigger and FacilityCircuitBreaker if lists empty.
- ReportStructuralDamageOnServer(damageAmount,epicenter): server only, ignore after total collapse, subtract and clamp at zero. Broadcast tremor severity 1-currentIntegrity/maxIntegrity. Crossing warning threshold trips random breaker; crossing critical threshold sounds alarm; zero starts catastrophic cave-in.
- Update below critical threshold and above zero: collapse random room every 18s. Remove chosen room from list before invoking TriggerRoomCollapseServerRpc.
- TripRandomBreaker selects random breaker and switches off if currently powered.
- CatastrophicCaveInRoutine sounds alarm and collapses remaining rooms at 1.2s intervals.
- TriggerTremorClientRpc plays groan with pitch .8–1.05, volume clamped .3–1; Camera.main within 25m receives LocalCameraTremor with intensity severity*.12 and duration .6s.
- LocalCameraTremor multiplies localRotation each frame by random Euler offsets scaled by intensity*15 and linear damping.
- PlayAlarmClientRpc plays siren at .85 volume.

## Owner integration
- DestructibleStructure: add isLoadBearingPillar=false; on first destruction report pillar or wall penalty.
- PipeNode: report 3 integrity points on burst.
- ExtractionQuotaMonitor: display rounded integrity percentage; amber below 60, flashing red below 30.
- Protect extraction room by excluding its RoomCollapseTrigger.
- Connect destruction, explosive pipe rupture, room collapse and sector blackouts into cascading facility failure and evacuation pressure.

## Review notes (not tested)
- Normalize thresholds against maxIntegrity; validate finite positive damage and maxIntegrity, deduplicate destruction events, and use configured pipeBurstPenalty instead of hardcoded 3. Guard singleton before reading penalty fields.
- Register procedural rooms after generation readiness; explicitly exclude extraction and protected routes, rather than relying on absence of a component. Validate reachable evacuation paths and mission solvability throughout collapse.
- Use trusted server methods rather than unrestricted RPCs; queue cascading events to avoid reentrant damage and duplicate collapse sequences. Define terminal round outcome and cancellation/reset behavior.
- Initial collapse timer is zero, so first critical collapse is immediate. Select only powered breakers and eligible intact rooms; avoid wasting random selections. Use independent recorded encounter RNG.
- Camera rotation multiplication accumulates drift and conflicts with player look and other shake effects; use bounded additive camera effects with restoration and reduced-motion settings. Bind local owned camera, not Camera.main. Avoid excessive flashing and audio overlap.
- Replicate persistent warning/alarm/collapse state for late join; transient RPCs alone are insufficient. Coordinate with existing structural, coolant, electrical, procedural and round systems.
- Global integrity is a gameplay abstraction, not physical structural analysis. Consider local support/dependency graphs if needed.
- Test threshold crossings, simultaneous damage, cascading failures, protected extraction, late join, dedicated server, round reset and performance. Full script not archived verbatim; interfaces, parameters, behavior and integration preserved.
