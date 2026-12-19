# Cooperative player tools and monster stun
Owner-supplied experimental research; condensed reference, uncompiled and untested.

## PlayerToolController.cs
NetworkBehaviour with flashlightBeam, maxBattery=100, batteryDrainRate=2.2/s, flashlightStunRange=11m, flashlightStunAngle=22 degrees; NetworkVariable<bool> isFlashlightOn=false and NetworkVariable<float> currentBattery=100.
Radar: radarRange=22m, radarCooldown=4.5s, monsterLayer, toolAudioSource, radarPingClip, radarThreatAlertClip, local radar timer.
Wrench: playerCamera, wrenchRange=2.5m, wrenchCooldown=1.1s, wrenchSwingClip, pipeFixClip, monsterHitClip, local wrench timer.
- OnNetworkSpawn subscribes to flashlight state and initializes beam enabled.
- Update: server handles battery and light stun; owner handles T flashlight toggle, Q radar, left mouse wrench, local cooldowns.
- ToggleFlashlightServerRpc toggles if battery >1, otherwise off.
- HandleServerBatteryAndLightStun drains battery, switches off at zero, OverlapSphere monsterLayer within range, cone angle and raycast using ~monsterLayer; invokes MonsterStunReceiver.ApplyFlashlightExposure(deltaTime).
- PulseRadarScanner uses local OverlapSphere within 22m, plays alert or ping; SoundEmitter.EmitNoise(transform.position,14).
- UseWrenchServerRpc(origin,direction) plays swing, raycasts within 2.5m; if PipeNode burst, clears isBurst, recalculates PipeNetworkManager and plays repair; otherwise resolves MonsterStunReceiver in parent and stuns 3.5s, plays hit.
- PlayToolSoundClientRpc selects swing/repair/hit by integer 0/1/2.

## MonsterStunReceiver.cs
NetworkBehaviour with NavMeshAgent, RagdollAnkleDragger, flashlightBurnThreshold=1.8s; private exposure timer and stunned flag.
ApplyFlashlightExposure(deltaTime): server only, ignore while stunned, accumulate exposure; threshold resets timer and calls StunMonsterOnServer(3s).
StunMonsterOnServer(duration): server only, ignore if already stunned, start coroutine. Set stunned, release dragged ankle, stop enabled agent, wait duration, resume enabled agent, clear stunned.

## Owner gameplay loop
- Explore and repair: flashlight/radar, valuable ObjectiveItem samples, repair burst coolant or biological pipes.
- Escalating threats: HorrorAIDirector, VentCeilingAmbush, MultiplayerSoundHunter, VoiceMimicBank, ClientHallucination.
- Rescue and extraction: MultiplayerPlayerRagdoll, RagdollAnkleDragger, wrench/light stun, recover body to ExtractionZoneController, revive and extract.
- Distinct cooperative roles: scanner/navigation, repair, rear guard.

## Review notes (not tested)
- Server must enforce tool ownership/equipped state, alive state, cooldowns, battery and range; never trust arbitrary client ray origin/direction. Use existing input and interaction contracts.
- Radar example detects presence in a sphere, not directional motion; decide intended semantics. Local static noise event does not reach server; use authoritative noise events. Validate hidden-entity information disclosure and audio replication.
- Use explicit occlusion layers, null checks, replicated flashlight pose, deduplicated entity hits (multiple colliders or players can multiply exposure), exposure decay and bounded sensor tick rates. maxBattery is unused in initialization. Unsubscribe named callbacks on despawn.
- Pipe repair should use authoritative existing coolant/repair API and mission conditions rather than directly mutate burst flag.
- Stun must coordinate AI, surface crawling, ambush and attack states, not merely NavMeshAgent.isStopped; other controllers can override it. Check isOnNavMesh, restore prior state safely, handle cancellation, immunity, repeated stun and replicated presentation.
- Use authoritative ankle release, not client-only joint cleanup. Test rescue, contested interactions, dedicated server, late join, battery depletion, occlusion, repair, multiple colliders, and performance.
- The supplied examples do not establish a working end-to-end prototype; integration and testing remain necessary. Voice mimic requires explicit consent and privacy controls.
- Full scripts not archived verbatim in this commit; interfaces, logic, parameters and design preserved as condensed notes.
