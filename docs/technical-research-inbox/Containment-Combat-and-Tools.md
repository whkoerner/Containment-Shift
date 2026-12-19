# Containment combat and improvised tools
Owner-supplied game design research; condensed, uncompiled and untested. All equipment below is fictional gameplay.

## Tool concepts
- Pneumatic rivet/bolt gun: ranged knockback, pins light anomalies for 4s; noisy 2s hand-pump reload attracts Sound Hunters.
- Arc-discharge shock prod: close-range rescue stun, forces entity to release dragged teammate; costs 25% shared flashlight battery per zap.
- Chrono-stasis canister: throwable creates 5s local slow-motion bubble, allowing escape or bulkhead closure.
- Thermal plasma cutter: opens jammed doors or removes entity armor; rapid overheating, bright sparks.
Design intent: clunky, loud, limited tools rather than conventional shooter combat.

## Entity reactions
- Readable .6s attack wind-up: rear up, flare veins or jaw click; dodge/stun opportunity.
- Additive hit flinch on head/torso without interrupting locomotion.
- Phase-banishment: contortion and dark flux dissolve, retreat to vents, 45s respawn delay rather than permanent death.
- Passive entities may enter berserk state after incomplete stun; erratic sprint, wider jaw and faster footstep audio.

## ContainmentWeapon.cs
NGO NetworkBehaviour; WeaponMode enum ShockProdMelee, PneumaticRivetGun; default rivet. fireOrigin, range=18m, stunDuration=3.2s, knockbackForce=14, fireCooldown=1.6s, noiseRadius=22m; hitMask, muzzleFlashVfx, weaponAudio, fireClip, hitArmorClip.
Owner Update uses left mouse and local cooldown, sends FireWeaponServerRpc(origin,direction). Server emits SoundEmitter noise, broadcasts fire effects, raycasts. MonsterStunReceiver receives stun; TriggerMonsterFlinchClientRpc receives NetworkObjectReference and direction*knockbackForce, triggers Animator HitFlinch and hit audio. DestructibleStructure receives 45 damage at hit point. Fire effects play particles and sound on clients.

## Review notes
- Server validates equipped tool, alive state, cooldown, resources, origin/direction, range and hit eligibility; reuse existing input and damage contracts.
- WeaponMode is unused; melee/ranged behavior, reload, battery costs, pinning, canister and cutter are proposed, not implemented.
- Impulse argument is unused; actual knockback absent. Pipe damage also absent despite comment. Use authoritative movement/physics and structural damage APIs.
- Flinch must coordinate Animator, procedural IK and network presentation. Banishment needs authoritative retreat state and director cooldown. Telegraph attacks with accessible cues.
- Preserve rescue-oriented balance and distinct counterplay, avoid trivializing entities or creating mandatory combat. Validate friendly-fire policy, structural consequences, multiplayer and performance.
- Full script not archived verbatim; interfaces, logic, parameters and creative ideas preserved. No production changes or tests.
