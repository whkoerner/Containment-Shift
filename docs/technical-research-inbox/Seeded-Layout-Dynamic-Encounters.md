# Seeded layouts and dynamic encounters
Owner-supplied experimental research; condensed reference, not compiled or tested.

## Design
Replayable shared facility seeds preserve rooms, corridors, pipe topology, loot and destructible placement; independent server encounter randomness and live telemetry vary monster roster, timing, patrols and ambushes. Geometry uses isolated System.Random(layoutSeed); loot/destructibles server-spawned from stable seed; encounter RNG independent of layout. Network authoritative entity spawns, not client AI simulation.

## UnseededHorrorDirector (SeededMapUnseededMobs.cs)
NGO NetworkBehaviour; List<HorrorAIDirector.EntitySpawnEntry> monsterRoster, obstacleMask, threatBudget=1.5, maxBudget=8, baseRegenPerSec=.22, spawnTickInterval=5; discoveredVentPoints list populated after facility generation.
- OnNetworkSpawn disables nonserver component; server initializes System.Random(Guid.NewGuid().GetHashCode() ^ Environment.TickCount), subscribes SoundEmitter.OnNoiseEmitted; unsubscribe on despawn.
- Noise heat increases radius*.015 capped 1.5; decays .1/s; regeneration = baseRegenPerSec*(1+heat), capped maxBudget.
- Spawn checks randomized interval = spawnTickInterval*(.65+NextDouble()*.85).
- Clean despawned activeInstances; select affordable roster entry under per-type cap using independent RNG.
- PickRandomUnseenVent: reject within 12m of any player; require within 38m of at least one; reject visible point within 65-degree camera angle and unobstructed ray. Select random valid vent.
- Instantiate NetworkObject, Spawn(true), add active instance, subtract cost; configure VentCeilingAmbush hide spot and EnterVentAmbush when present.
- Intended live telemetry includes noise, flashlight use, patrol/ambush adaptation; example only implements global noise heat and spawn visibility.

## Lobby and monitor
Optional TMP seed input; blank chooses random layout seed; numeric or text seed supported. Owner suggests GetHashCode() for text, assign layoutSeed before loading facility. Display SEED: #value on extraction monitor. Never globally Random.InitState(layoutSeed).

## Review notes (not tested)
- Do not use string.GetHashCode() for persistent shareable seeds; use documented stable hash and canonical text encoding, or parse numeric seeds. Include generator version/content hash in share codes.
- Independent encounter RNG is still seeded pseudorandom, not cryptographic; generate a run seed independently and log it for debugging/replay while keeping it separate from public layout seed. Separate layout, loot, encounter and cosmetic streams. Determinism requires stable ordering, versioned algorithms and layout verification, not seed alone.
- Extend existing director rather than create competing director; retain relief phases, global active-threat caps, bounded difficulty and validated spawn compatibility. Current example has no phase logic or patrol implementation.
- Use authoritative living-player registry and replicated view poses; camera point visibility does not guarantee hidden whole entity. Validate vent occupancy, connectivity, clearance and entity compatibility.
- Noise events must be server-authoritative, deduplicated and rate-limited; microphone participation requires consent. Global noise heat does not encode spatial player activity.
- Persist host-selected seed through session/scene transition using existing session contracts; validate readiness and late join. Test same seed layout/loot hashes across runs, independent encounter variation, recorded run-seed reproduction, split squads and no valid spawn.
- Full script not archived verbatim; interfaces, logic, parameters and design preserved as condensed notes.
