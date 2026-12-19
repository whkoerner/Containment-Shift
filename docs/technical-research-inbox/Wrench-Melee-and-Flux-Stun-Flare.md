# Wrench melee and Flux stun flare
Owner-supplied candidate game mechanics; condensed, uncompiled and untested.

## IMonsterTarget.cs
Shared interface: void ServerApplyStun(float stunDuration, Vector3 knockbackDir, float knockbackForce). Integrate Hound, Dropper, Leech and other archetypes with existing stun receiver and rescue mechanics.

## NetworkWrenchMelee.cs
NGO NetworkBehaviour on wrench. Left click remains ratchet, right click initiates owner animation. Range 2.2m, spherecast radius .55m, stun 2.2s, knockback 7, cooldown 1.1s. Windup local rotation offset Euler(0,-35,20), strike (15,75,-45); interpolation rates 10,16,5 for windup/strike/recovery. RequestWrenchHitServerRpc receives camera ray, spherecasts monster layer, resolves IMonsterTarget in parent, applies stun. ClientRpc emits clang noise radius 16m priority 2. Proposed stamina cost not implemented.

## FluxStunFlare.cs
Rare crate utility, NGO NetworkBehaviour requiring Rigidbody. ServerThrowFlare guards server and ignition state, enables physics, applies throw impulse plus upward 2 and random torque 8. Proposed throw force 12. Fuse 1.5s, overlap sphere radius 9m, stun 4.5s, knockback 5. ClientRpc plays arc particles, enables light intensity 25/range 20m, emits noise radius 35m priority 3. Despawn after 1.2s. Proposed player glare and fuse hiss not implemented.

## Review notes
- Reuse existing MonsterStunReceiver and authoritative state arbitration; support resistance, leech detachment and victim release without competing navigation controllers.
- Validate equipped item, sender, alive state, stamina, cooldown, aim and range on server. Derive ray from trusted player pose; block hits through walls. Current cooldown is client-only and animation duration differs from configured cooldown.
- Emit gameplay noise on server, including dedicated server; ClientRpc is for presentation. Deduplicate flare hits by entity, validate occlusion and safe zones.
- Make throw an atomic inventory transaction, synchronize ignition/fuse state and handle late join, despawn and cancellation. Use existing network physics ownership.
- Provide reduced-flash accessibility settings; player glare requires separate local presentation and gameplay policy.
- Candidate assets: wrench pivot and swing animation, flare canister, fuse audio, cyan arc VFX and impact sounds.
- Test remote clients, repeated requests, stamina, wall occlusion, multi-collider entities, rescue, leech detachment and flare lifecycle. No production changes or tests; scripts preserved in condensed form.
