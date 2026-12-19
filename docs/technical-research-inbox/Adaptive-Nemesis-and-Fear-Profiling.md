# Adaptive Nemesis and fear profiling
Owner-supplied candidate research; condensed, uncompiled and untested.

## PlayerFearProfiler.cs
Owner-side yaw angular velocity threshold 850 degrees/s; reports flick counts and loud vocal events to server. Proposed recent scream slice 2 seconds (concept 2.5), maximum five clips, six-second capture cooldown. Circular buffer extraction and local AudioClip storage. Tool and hiding habits proposed but not implemented.

## MonsterEvolutionDirector.cs
Persistent NGO manager with aggregate jump-scare flinch and loud scream counters. Hallucination trait threshold six flicks, mimic trait threshold four screams, stage clamp((flicks+screams)/4,0,3). Supplied implementation aggregates squad data despite per-player concept.

## CustomNemesisMonster.cs
Modular bone attachments: stage 1 claws/eyes, stage 2 vocal sac, stage 3 shadow aura. On spawn enables cumulative stage parts. Proposed mimic playback every 14–28 seconds, pitch .72–.88, using local captured clips and spatial audio. Hallucination and behavioral mutations remain concepts.

## Integration and safeguards
- Treat telemetry as gameplay proxies, not reliable biometric or psychological fear measurements. Prefer opt-in adaptive difficulty based on in-game actions; disclose microphone recording separately, require explicit opt-in for capture and replay, provide disable/delete controls and synthetic fallback. Do not silently record or share voice. Keep clips session-local by default; avoid persistent personal profiles.
- Rate-limit and validate server reports, debounce flicks, handle zero delta time, normalize sensitivity and accessibility settings. Avoid punishing players for disability or ordinary movement. Use bounded adaptation and preserve viable counterplay.
- Existing one-second mic buffer cannot provide two seconds of audio; handle channels, wrap, readiness and clip disposal. Local clips do not automatically replicate to teammates; any shared playback requires separate consent and bounded transport. FindFirstObjectByType does not identify the local owner reliably.
- Use server-selected replicated mutation descriptors and independent director RNG; avoid competing AI controllers. Sync late joins, enforce spawn budgets, reset session state, and distinguish individual from squad adaptation.
- Asset Studio candidates: compatible modular rig sockets, extra eyes/claws, vocal sac, armor, shadow VFX; validate attachment geometry, animation, collision, LOD and material compatibility.
- Test consent disabled, no mic, telemetry abuse, stage transitions, late join, cleanup, counterplay and accessibility. No production code or tests; scripts preserved in condensed form.
