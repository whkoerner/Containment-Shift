# Socket pickups, ratcheting valves and disaster effects
Owner-supplied experimental research; condensed, uncompiled and untested.

## SocketPickup.cs
MonoBehaviour on dropped socket prefab, Rigidbody and collider, Interactable layer. socketSize="14mm" (candidate 10/14/18mm). PickUp(FluxDrill playerDrill): if socket attached, PopOffSocket(drill.transform.right); ReattachSocket(socketSize); Destroy pickup. Proposed E interaction raycasts from camera viewport center within drillRange, resolves SocketPickup and calls PickUp.

## FluxWrench.cs
MonoBehaviour with wrenchPivot, crankAngle=45 degrees, crankSpeed=12, reachRange=2.5m, valveLayer. Start binds Camera.main. Left click when not cranking starts coroutine. Raycast viewport center; PipeValve.TurnValve(.2) on hit. Cache local rotation; power stroke toward start * Euler(0,0,-45) using Quaternion.Lerp and deltaTime*12; reset stroke at 1.5x speed. Ratchet audio proposed at turnaround. Clear cranking flag.

## PipeValve.cs
closedProgress=0, isSealed=false. TurnValve(amount) ignores sealed valve, clamps progress, rotates local Z by 72 degrees per call. At progress 1 marks sealed and calls parent FluxPipe.OnBoltSecured. Intended five cranks for closure.

## DisasterEffect.cs
MonoBehaviour on fractured pipe prefab. FluxPipe.DisasterType, duration=8s, effectRadius=10m, suctionForce=25, roomLights array. Start lightning coroutine if LightningSurge. Update advances timer, destroys component at duration, otherwise earthquake or tornado effect.
- Earthquake: Camera.main within radius gets random localPosition offset inside sphere*.08.
- Tornado: OverlapSphere, resolve attached Rigidbody, pull direction toward breach, swirl=Cross(pullDir,up), AddForce((pullDir+swirl*.5)*25).
- Lightning: randomly toggle room lights every .05–.25s, intended to leave lights off after duration.
- Intended loop: pressure warnings, matching drill sockets on bolts, quieter wrench on heavy valves, rupture knocks sockets loose and triggers distinct disaster effects.

## Review notes
- These are local prototypes, not completed multiplayer systems. Use authoritative existing grab, inventory, repair, flux and disaster contracts. Socket swaps must be atomic, preserve size and condition, and prevent duplicates. Validate ownership, reach, line of sight and equipped state.
- Server validates crank timing and progress; valve rotation should derive from progress and authored axis. Keep valve state separate from bolt counts; avoid counting a valve as an extra bolt. Support reopening and interrupted strokes.
- Explicitly pass disaster type into spawned effect; previous FluxPipe example does not do so. Use authoritative physics ticks, deduplicated rigidbodies, bounded queries and forces, and existing player movement modifiers for CharacterController players.
- Earthquake overwrites camera position and never restores it; use additive bounded camera effects with reduced-motion options. Lightning coroutine may be stopped by component destruction before final cleanup; persist authoritative electrical damage through breaker system. Avoid rapid flashing and offer accessibility alternatives.
- Test socket swaps, concurrent cranks, interrupted animations, disaster cleanup, network synchronization and performance. Full scripts not archived verbatim; interfaces, logic, parameters and setup preserved. No production changes or tests.
