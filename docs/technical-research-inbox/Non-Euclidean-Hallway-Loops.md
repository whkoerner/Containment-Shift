# Non-Euclidean hallway loops
Owner-supplied experimental reference; condensed, uncompiled and untested.

## NonEuclideanLoopHallway.cs
NGO NetworkBehaviour on corridor trigger. BreakLoopRule enum WalkBackward, FlashlightOff, BothRequired; default FlashlightOff. References loopStartAnchor, loopEndAnchor, optional linkedFluxPipe, spatialWarpAudio, subtlePhaseHumClip. NetworkVariable<bool> isLoopActive=true; private retrigger cooldown.
- Update decrements cooldown; server sets active to linked pipe burst state when present.
- OnTriggerStay checks active/cooldown, collider NetworkObject and IsOwner; skips if escape rule satisfied. Hallway direction = normalized end-start; if CharacterController exists, require velocity dot hallway direction >.1. Perform fold.
- Escape check: facing backward if player.forward dot hallway direction < -.35; light off if PlayerToolController absent or flashlight off. Apply selected rule.
- Fold: cooldown .25s; positionDelta=start.position-end.position; temporarily disable CharacterController, add delta to player world position, reenable controller; Physics.SyncTransforms; optional phase hum pitch .92–1.08, volume .45.

## Owner architectural and creative rules
- Identical corridor segments with exact matching landmarks, anchor orientation and repeated geometry; extend identical hallway 10–15m beyond anchors or use a corner to conceal seam.
- Match ceiling lights, floor grates, pipe spacing, props and rotation across corresponding viewpoints.
- Increment per-player loop count; on second repeat tilt a sign or spawn local shadow hallucination as a clue.
- Individual escape conditions may separate teammates: flashlight-off player passes while flashlight-on player loops. Proximity voice reinforces disorientation.
- Link activation to nearby chrono-flux rupture; escape by backward walking, extinguishing flashlight, or both.

## Review notes (not tested)
- Owner-only transform writes are not inherently authoritative or synchronized. Use existing movement/network teleport contract, server validation and optional predicted local presentation; Physics.SyncTransforms only updates local physics, not networking.
- Sample changes world position but does not explicitly preserve velocity, controller state or carried items. Preserve movement momentum and camera pose through supported APIs; validate destination clearance and avoid teleporting into occupied geometry.
- Facing backward differs from walking backward; define intended rule and ensure forward-motion gate does not contradict it. Missing tools should not silently bypass unless intended.
- Cooldown is shared per component, not per player; track individual crossing state, direction and cooldown. Resolve player root from child colliders, guard anchors and degenerate offsets, preserve original controller enabled state.
- Seamlessness requires matching lighting, shadows, audio, reflections, particles, props and visible dynamic actors; no guarantee of zero hitching. Use preloaded geometry, test at varied angles and speeds.
- Provide discoverable escape clues, bounded repeat count or fallback rescue, and ensure procedural mission/extraction reachability. Coordinate AI navigation, carried bodies, physics props and proximity voice across spatial folds.
- Test host/dedicated server, simultaneous players, latency, flashlight changes, backward movement, repair deactivation, repeated crossings and camera continuity.
- Full script not archived verbatim; interfaces, algorithm, parameters and design preserved as condensed notes.
