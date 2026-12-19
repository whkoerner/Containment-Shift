# Multiplayer player ragdoll, body carrying and extraction revival

Owner-supplied research; condensed implementation reference, not compiled or tested. Inspired by Lethal Company and R.E.P.O.

## Architecture
Keep dead player's NetworkObject spawned to preserve identity, spectating, voice integration and body recovery. Server-owned isDead NetworkVariable<bool> and carrierClientId NetworkVariable<ulong> (ulong.MaxValue = no carrier). Switch animated character to ragdoll and allow teammates to recover body at extraction or revive station.

## MultiplayerPlayerRagdoll.cs
References: characterAnimator, CharacterController (or physics movement equivalent), aliveOnlyScripts, hipsRigidbody, ragdollRigidbodies, ragdollColliders, playerCamera, thirdPersonDeathCamPivot.
- OnNetworkSpawn subscribes to isDead changes and applies current state.
- KillPlayerServerRpc(Vector3 launchForce), RequireOwnership=false: sets isDead true and broadcasts ApplyDeathImpulseClientRpc, which applies impulse to hips.
- SetRagdollState toggles animator, controller, alive scripts, limb kinematic state, collision detection and colliders. Owner camera parents to death pivot with zero local position/rotation.
- FixedUpdate: if dead and carried, set hips kinematic and lerp position/slerp rotation toward carrier hold point at fixedDeltaTime * 15; otherwise release kinematic state.
- ToggleCarryBodyServerRpc(ulong requesterId, bool startCarrying), RequireOwnership=false: sets carrier ID and broadcasts SyncCarrierClientRpc.
- SyncCarrierClientRpc looks up ConnectedClients[carrierId].PlayerObject.GetComponent<PlayerBodyCarrier>().bodyCarryPoint.
- RevivePlayerOnServer(Vector3 revivePosition): server-only, clears carrier ID, moves root, sets isDead false, broadcasts ResetCameraClientRpc.
- ResetCameraClientRpc moves root and restores owner camera to root at local (0,1.65,0), identity rotation.

## PlayerBodyCarrier.cs
References: playerCamera, bodyCarryPoint, ragdollLayer. interactRange 2.8m. Owner-only Update; E key toggles carrying. Raycast from camera forward to ragdoll collider, resolve MultiplayerPlayerRagdoll via GetComponentInParent, check isDead, request carry using OwnerClientId. Local _carriedBody tracks selection.

## Owner setup notes
- Unity ragdoll wizard generates limb rigidbodies, colliders and CharacterJoints; assign hips and arrays.
- Dedicated Ragdoll layer; configure Player/Ragdoll collision matrix to avoid launching living carriers.
- Keep proximity voice attached to ragdoll hips where appropriate; dead players can communicate while being dragged.
- Extraction zone or revive station calls server revival.

## Technical review notes (not tested)
- Critical: unrestricted KillPlayerServerRpc permits arbitrary clients to request deaths; replace with trusted server damage path. Never trust supplied requesterId; derive sender from RPC metadata and validate alive state, range, line of sight, ownership and availability. Clamp impulses.
- Server-authoritative ragdoll physics; do not independently simulate and apply impulses on every client without a synchronization strategy. Dedicated server must apply death impulse too. Evaluate networked hips plus cosmetic limbs versus replicated bone poses.
- ConnectedClients is server-side in NGO; resolve carrier through replicated NetworkObjectReference or existing player registry on clients. Handle late join, disconnect, contested pickups, despawn and carrier death.
- Use existing grab, input and movement contracts; no competing E interaction or CharacterController/Rigidbody architecture. Carry request must receive authoritative acceptance before local state changes.
- Restore original camera parent, pose and component states; unsubscribe named handlers on despawn. Guard null references. Reset ragdoll velocities and pose on revive; synchronize teleport and validate safe extraction position. Clear stale carrier references.
- Validate extraction rules, costs, revive eligibility and voice/spectating policy against Creative Bible; keeping NetworkObject alive alone does not guarantee voice continuity.
- Test host/dedicated server, two carriers racing, death while carrying, disconnect, late join, revive, repeated death, collision and performance.
- Full supplied scripts are not archived verbatim in this commit; this document preserves their behavior, interfaces, parameters and setup as condensed research.
