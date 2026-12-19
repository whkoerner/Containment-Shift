# Flux medical reconstitution
Owner-supplied fictional gameplay research; condensed, uncompiled and untested.

## FluxMedStation.cs
NGO NetworkBehaviour linked to PipeNode. minFluxRequired=.5, fluxCostPerRegen=.45, channelDuration=3.5s; TMP stationScreenText, chronoHealParticles, stationAudio, rewind hum and completion chime. NetworkVariable<float> channelProgress=0; private channeling flag.
- ChannelFluxHealServerRpc(playerRef,deltaTime), RequireOwnership=false: reject missing/burst pipe or fill below .5; accumulate progress, start effects; at 3.5s reset progress/effects and resolve player reference.
- CancelChannelServerRpc resets progress and effects.
- Completion subtracts .45 from normalized pipe fill (clamped zero), clears LimbDismembermentSystem.severedMask, emits gameplay noise radius 20m, plays completion chime.
- Monitor displays ruptured supply, insufficient flux percentage, rewind progress or hold-E prompt; red/amber/cyan/teal status colors.
- Effects RPC starts/stops particles and hum.

## FluxAutoInjector.cs
NGO NetworkBehaviour; NetworkVariable<int> charges=1; speedBoostDuration=8s, speedBoostMultiplier=1.45; clientHallucinationPrefab, injectorAudio, hissInjectClip.
- Owner left click calls UseInjectorServerRpc(NetworkObject). Server checks charges, decrements, resolves target, disables PlayerLimpAndBleed, broadcasts side effects with target owner ID.
- All clients play hiss; target client spawns local hallucination 4.5m behind Camera.main.
- Intended field use: self injection or right-click teammate, stop bleeding, temporary chrono-haste and time-echo hallucination.

## Owner gameplay direction
Healing competes with damper charging and disaster containment (85% charge threshold). Empty injector can be refilled from burst pipe via F; dangerous leaks become field resources. HUD prompt: "[HOLD E] Rewind Tissue (Drains 45% 4D Flux)".

## Review notes (not tested)
- Server must own channel timing, target reservation, range, eligibility, cancellation and resource transaction; never trust client deltaTime or arbitrary target reference. Prevent simultaneous users pooling progress or canceling others.
- .45 subtraction is 45 percentage points, not 45% of current supply. Use actual conserved flux quantity and existing solver; direct fill edits may be overwritten. Reserve supply and atomically consume on completion.
- Clearing limb mask alone does not restore health, limb health, movement, IK or bleeding. Use authoritative medical/injury API; define revival eligibility separately.
- Injector sample does not implement haste, teammate targeting, refill or limb regeneration. NetworkObject may refer to equipped item rather than player. Validate target before consuming charge; replicate bleeding state instead of disabling whole limp component, which can leave camera effects stuck.
- Use bounded local hallucinations, owned camera binding, accessibility settings, event-driven UI and persistent channel state for late join. Preserve old scent nodes until expiration as intended.
- Integrate existing coolant/flux, inventory, interaction, injury and mission systems. Test resource competition, interrupted channel, simultaneous users, insufficient supply, repair, refill, expiry, late join and round reset.
- Full scripts not archived verbatim; parameters, interfaces, behavior and design preserved. No production changes or tests.
