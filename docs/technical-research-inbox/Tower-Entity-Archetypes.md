# Tower entity archetypes
Owner-supplied candidate research; condensed, uncompiled and untested.

## Acoustic Juggernaut / Reverb Hound
Blind armored vibration hunter. Counterplay: quiet ratchet, crouch walking, silence, thrown socket decoys.
AcousticJuggernautAI.cs: NGO NetworkBehaviour requiring NavMeshAgent; server subscribes/unsubscribes SoundEmitter.OnSoundEmitted on network spawn/despawn. Hearing multiplier 1.8, patrol speed 2m/s, charge speed 9.5m/s, proposed collision stun 3s. On hearing sound within scaled radius while not stunned, charge toward sound origin. At remaining distance <.8m with path ready, end charge, restore patrol speed and pause 1.5s. Stun timer controls agent.isStopped.

## Shaft Lurker / Ceiling Dropper
Ceiling ambusher above shafts and repair points; drops, grabs and drags victim. Counterplay: sustained flashlight exposure and checking ceilings.
ShaftDropperAI.cs: server-authoritative states ClingingToCeiling, DroppingAmbush, DraggingVictim, FleeingLight. Drop trigger radius 3.5m, max drop height 11m, player layer; light exposure threshold 1.2s. On spawn disable agent and set Rigidbody kinematic. Downward SphereCast detects player; drop enables gravity, emits sound radius 20m priority 2, invokes floor navigation after .8s. Floor navigation sets kinematic, enables agent, sets DraggingVictim. Exposure accumulates and selects random NavMesh point within 15m, flee speed 8m/s; despawn on arrival.

## Flux Leech / Saboteur
Fast spider-like energy parasite targets sealed pipes rather than players, unbolts repairs and drains Flux. Wrench or stun flare dislodges it; proposed defeat causes localized Flux pop and socket detachment. No script supplied.

## Integration and review
- Extend shared authoritative entity state machine, sound bus, director, stun, surface traversal and drag systems; avoid competing movement writers.
- Hound lacks actual patrol destinations, collision stun, damage and priority handling. NavMesh pathing is not a blind straight charge; implement telegraphed charge and collision behavior separately. Validate reachable sound destinations and rate-limit retargeting.
- Dropper spherecast needs obstruction and eligible-player checks. Fixed .8s delay does not guarantee landing, especially from 11m; use collision/landing detection and NavMesh sampling. EnableFloorNavigation overwrites FleeingLight state; fix transition ownership and cancel pending callbacks. Exposure needs decay/reset, actual LOS and bounded accumulation. Dragging and attack behavior are not implemented. Random flee point is not necessarily a dark vent.
- Leech requires authoritative bolt state, repair reversal, resource conservation and explicit harvested-versus-unbanked Flux policy. Prevent repeated harvesting exploits and impossible objectives.
- Candidate assets: armored eyeless hound with charge tell, ceiling-clinging creature with claw/jaw anchors, translucent spider-like leech with pipe attachment points. Include rig, locomotion, hit reaction and audio cue metadata.
- Test decoy noise, occlusion, charge collision, safe-zone exclusion, shaft landing, light interruption, rescue and pipe sabotage. No production changes or tests; supplied scripts not archived verbatim.
