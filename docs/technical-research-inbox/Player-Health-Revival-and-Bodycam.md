# Player health, revival and bodycam spectating
Owner-supplied candidate gameplay research; condensed, uncompiled and untested.

## NetworkPlayerHealth.cs
NGO NetworkBehaviour with static AllPlayers registry, maxHealth=100, NetworkVariables currentHealth=100 and isDead=false. References playerCamera, bodycamMount, playerVisuals, reviveInteractCollider and movementScript.
- OnNetworkSpawn registers player, initializes server health/death state, enables camera only for owner, disables revive collider, subscribes to death changes. OnNetworkDespawn removes player and callback.
- ServerTakeDamage(amount) server-only, ignores dead players, subtracts health clamped at zero; death sets flag and checks squad wipe.
- RequestReviveServerRpc(), RequireOwnership=false, revives dead player at 50 health.
- Death state toggles movement and revive collider; owner switches from first-person camera to BodycamSpectator and back on revival.
- Squad wipe counts living registered players and calls ExtractionElevator.CheckForEarlySquadWipe.

## BodycamSpectator.cs
Local MonoBehaviour singleton with dedicated spectatorCamera, bodycamOverlayUI, TMP spectatingNameText. Awake disables camera and overlay. Enter enables both and cycles to living teammate; Exit clears target and disables both. Left click cycles living players; camera follows bodycam mount position and interpolates rotation at rate 15. Missing target triggers cycling. No survivors displays SIGNAL LOST - ALL UNITS DOWN; otherwise displays engineer ID. Proposed VHS grain, scanlines, battery indicator and LIVE FEED presentation.

## Revival interaction
Raycast within 2.5m, resolve downed NetworkPlayerHealth and request revival. Proposed Flux Defibrillator equipment or 50 unbanked Flux cost. Physical body/beacon and dragging are intended integrations, not implemented by supplied scripts. Referenced hierarchy SVG not supplied.

## Review notes
- Integrate existing ragdoll, limb injury, medical, spectate voice, extraction and squad-wipe systems rather than duplicate death state. Distinguish downed, dead, mutated and revived states.
- Validate server damage amounts, revive requester, alive status, range, LOS, equipment and resource cost. Atomic revival and currency transaction; prevent free or duplicate revival.
- Apply initial replicated death state on spawn; avoid enabling remote movement scripts. Preserve camera hierarchy, audio listener and input ownership.
- Current spectator target can remain valid after target dies; track player identity and revalidate eligibility. Handle disconnects, missing mounts, no survivors and scene changes. Avoid repeated allocations and per-frame failed cycling.
- Coordinate wipe grace period with possible revival; resolve terminal outcome once. Reset registries and singleton lifecycle.
- Provide reduced-motion/grain options and enforce existing spectator voice restrictions. Test late join, simultaneous deaths, contested revival, body recovery, camera restoration and dedicated server.
- Full scripts not archived verbatim; interfaces, parameters and behavior preserved. No production changes or tests.
