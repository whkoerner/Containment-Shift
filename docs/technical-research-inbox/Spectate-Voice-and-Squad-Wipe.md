# Spectating, voice policy and squad wipe
Owner-supplied experimental research; condensed, uncompiled and untested.

## SpectateVoiceFilter.cs
NGO NetworkBehaviour references DeadPlayerSpectateController, MultiplayerPlayerRagdoll, proximityVoiceOutput AudioSource; isWatchingOwnBody=true. NetworkVariable<bool> canSpeakInProximity=true, everyone read, owner write. OnNetworkSpawn subscribes to changes and mutes output when false. Owner Update permits speech when alive; when dead permits only own-body spectating. NotifySpectateTargetChanged(bool watchingOwnCorpse) updates local flag; call from ApplySpectateTarget with spectateIndex==0.
Intended policy: corpse-position proximity speech while watching own ragdoll, no proximity callouts while spectating living teammates. Integrate actual Vivox/Dissonance/SteamVoice hooks.

## SquadWipeWatcher.cs
NGO NetworkBehaviour singleton Instance, wipeCheckDelay=3.5s, private wipeSequenceStarted. Awake sets singleton. NotifyPlayerDiedOnServer checks server and pending flag; AreAllPlayersDead iterates ConnectedClientsList, skips missing PlayerObject, counts ragdoll.isDead, requires nonzero players and all dead. Start coroutine on wipe; wait 3.5s, recheck in case of revival; if still wiped call RoundProgressionManager.Instance.CompleteDayOnServer(depositedLootValue:0); clear pending flag.
Intended failure summary and reset to Day 1.

## New-day reset
After authoritative network scene loading completes, reset death and carry state on server, restore owner camera to original first-person head mount (example local position 0,1.65,0), teleport to extraction pod spawn points. Proposed ResetPlayerForNewDayClientRpc for presentation only.

## Review notes (not tested)
- Owner-writable speech permission is not enforceable anti-ghosting; derive policy from validated spectate state on server. Muting AudioSource is playback muting, not microphone capture control; use actual voice provider permissions/routing and apply initial state. Respect user mute and consent.
- Use authoritative participating-player registry, excluding spectators and loading players. Recheck on disconnect, revival and roster changes, not only death. Define zero-player behavior.
- Round completion must be idempotent and distinguish wipe from successful zero-loot extraction; sample does not itself guarantee Day 1 reset. Cancel stale timers on scene/session change and guard singleton lifetime.
- Reset server-owned NetworkVariables on server, not in ClientRpc. Restore cached camera parent/pose, input, animator, ragdoll velocities, joints, inventory and spectate state. Wait for scene readiness and validate spawn clearance.
- Bind UI to authoritative round and spectate events; no live UI binding implementation supplied.
- DeadPlayerSpectateController and RoundProgressionManager are referenced by submission but their full source is not present in this archive entry; verify existing implementations before integration.
- Test simultaneous deaths, revival during delay, disconnect, late join, dedicated server, repeated days, voice routing and camera restoration. Full scripts not archived verbatim.
