# Modular limb damage and dismemberment
Owner-supplied fictional game research; condensed, uncompiled and untested.

## Asset preparation
Separate limb submeshes along natural joint or suit seams while sharing armature and weights. Prepare hidden stump caps (including non-gory chrono-spark variants) and detached limb prefabs with Rigidbody and CapsuleCollider. Prefer mesh visibility switching over zero-scale bones and runtime slicing.

## LimbDismembermentSystem.cs
NGO NetworkBehaviour; LimbSlot enum LeftArm=0, RightArm=1, LeftLeg=2, RightLeg=3. SeverableLimb metadata: limbName, slot, boneTransform, limbSubMesh, stumpCapVisual, severedLimbPrefab, bloodOrFluxSpurt, limbHealth=45, isSevered. Four-entry array; isPlayer=true, monsterAgent, oneLegSpeedMultiplier=.45, goreAudioSource, limbSeverClip. NetworkVariable<byte> severedMask=0.
- OnNetworkSpawn subscribes to mask and applies initial state.
- DamageLimbServerRpc(slot,damage,hitForce), RequireOwnership=false: index validation, subtract limb health, mark severed at zero, set mask bit, broadcast detached prop and apply gameplay penalties.
- Apply mask toggles limb submesh or sets bone scale zero/one; toggles stump cap.
- ClientRpc plays particles/audio, instantiates cosmetic detached limb at bone pose, applies impulse plus up*2.5 and random torque*12, destroys after 18s.
- Monster penalties: count missing legs, multiply agent speed by .45 for one missing leg or .25 otherwise; Animator IsCrawling for two missing legs.
- Player penalties: right arm loss drops inventory; both legs lost invokes ragdoll death path.
- IsLimbSevered checks corresponding bit.

## LimbHitboxRelay.cs
MonoBehaviour with parentSystem and limbSlot; HitLimb(damage,hitForce) forwards to damage RPC. Candidate locational colliders on upper arms, forearms, thighs and calves.

## Owner integration
Connect fictional rivet tool and boiler blast damage to limb hitbox relay. Medical/bio-gel station or extraction regeneration resets mask on server. Missing spider-walk limb should be excluded from gait and IK scheduling. Intended gameplay includes reduced mobility and restrictions on two-handed tools.

## Review notes (not tested)
- Unrestricted damage RPC is unsafe; use trusted server damage pipeline, validated hitbox mapping, bounded damage and impulses. Do not trust client slot selection.
- Zero-scale bones can break skinning, IK, attachments and ragdoll physics; prefer separate renderers and cached rest transforms. Preserve original scales and capture detached pose before hiding.
- Four-bit layout is insufficient for arbitrary anatomy; use stable limb IDs and scalable masks. Array order and slot metadata must agree.
- Speed multiplication compounds and incorrectly slows monsters on arm loss; derive modifiers from baseline and current injury state. Coordinate AI, locomotion and animation. Disable affected constraints and reschedule gait, not just target GameObject.
- Regeneration must restore health, colliders, constraints, movement and inventory eligibility, not merely clear mask. Distinguish downed from dead state and integrate rescue policy.
- Cosmetic detached props should not affect authoritative physics; pool and bound effects. Late join applies persistent missing-limb state without replaying old effects. Unsubscribe callbacks and reset between rounds.
- Provide optional reduced-gore presentation (chrono sparks, suit damage, non-graphic effects).
- Test multi-limb damage, arbitrary limb counts, rig/LOD compatibility, regeneration, multiplayer authority and performance. Full scripts not archived verbatim; interfaces, parameters and logic preserved.
