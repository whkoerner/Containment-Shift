# Shift pacing and evacuation finale
Owner-supplied experimental research; condensed, uncompiled and untested.

## ContainmentShiftManager.cs
Server-authoritative NGO NetworkBehaviour. ShiftPhase enum MonitoringSuspense, DisasterImminent, EvacuationEscape. wavesRequiredToFinishShift=4, evacuationCountdownSeconds=60. References disasterController, extractionZone, extractionPodDoor, structuralIntegrity, shiftStatusDisplay (TMP), facilityPA, shiftCompleteAlarmClip, eerieAmbientDroneClip.
NetworkVariables currentPhase=MonitoringSuspense, wavesSurvived=0, escapeTimer=60; private evacuationStarted.
- OnNetworkSpawn server closes extraction pod door.
- Update displays phase UI on peers; server decrements escapeTimer during evacuation, reports 999 structural damage when timer reaches zero.
- OnDisasterWaveResolvedOnServer(bool wasContained): server only, ignore after evacuation starts; increment wavesSurvived; begin evacuation at required count, otherwise return to MonitoringSuspense.
- BeginShiftEndEvacuation: set started flag and phase, reset timer to configured duration, open pod door. If integrity >28, report damage equal to currentIntegrity-25. Find UnseededHorrorDirector, set threatBudget=maxBudget and spawnTickInterval=2.5s. Broadcast completion alarm.
- UI monitoring: wave count and maintain 4D flux/inspect pipes, cyan (.55,.85,.95). Imminent: next wave and containment surge inbound, amber (1,.65,.15). Evacuation: shift complete, evacuate immediately, countdown F1; white/red PingPong at Time.time*5.
- Wire DisasterWaveController.StartDisasterWarning to set DisasterImminent; ResolveDisasterImpact calls OnDisasterWaveResolvedOnServer(fluxContained).
- ExtractionZoneController.AttemptExtractionServerRpc additionally requires EvacuationEscape phase; intended recovery of downed teammates before deadline.

## Owner suspense design
- Quiet, claustrophobic monitoring periods before chaotic final 60-second evacuation.
- False-positive pipe rattles, steam hiss and nearby flickering lights without actual rupture encourage inspection of sight glasses.
- Burst flux pipes may trigger local-only time-echo hallucinations around corners within 12m of leak, preceding physical entities.
- Voice mimic lures from dark side rooms during monitoring; use explicitly consented voice replay or fictional prerecorded alternatives.
- Distant pipe groans, vent scratching and voices precede visual encounters.

## Review notes (not tested)
- Use authoritative shift state machine with terminal success/failure states, unique wave IDs and idempotent resolution. wasContained is unused; distinguish resolved waves from survival and containment success.
- Stop disaster scheduling at evacuation; sample does not do this. Timer expiration must trigger once and resolve actual round outcome, not repeatedly report damage. Determine who escaped from authoritative zone occupancy.
- Preserve safe extraction access and validate route traversal against 60s deadline; do not force unwinnable collapse or seal players inside/outside during active shift. Coordinate doors, electrical state and extraction interlocks.
- Forced integrity reduction to 25 can undermine successful engineering; evaluate earned evacuation difficulty and protected routes. Threshold >28 leaves values 25–28 unchanged.
- Director changes are not guaranteed immediate and must respect global threat caps and spawn compatibility; coordinate existing director rather than duplicate.
- Use server timestamps/bounded replication, stable phase events, late join and round reset. Avoid rapid flashing; offer accessible warning and reduced effects. Ambient drone field and suspense tricks are proposed, not implemented.
- Voice replay requires explicit opt-in, mute/withdrawal handling and temporary retention; no covert recording.
- Test four-wave progression, duplicate callbacks, early collapse, successful/failed containment, evacuation deadline, rescue, split squads, late join and repeated rounds. Reconcile with Creative Bible and existing mission/session architecture.
- Full script not archived verbatim; interfaces, parameters, behavior and design preserved as condensed notes.
