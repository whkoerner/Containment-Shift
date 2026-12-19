# Flux drill, bolts and pipe breaches
Owner-supplied experimental research; condensed, uncompiled and untested.

## FluxDrill.cs
MonoBehaviour on Drill_Root. socketMount, attachedSocketVisual, droppedSocketPrefab; currentSocketSize="14mm", spinSpeed=720 degrees/s, drillRange=2.5m, noiseRadius=15m, boltLayer, hasSocketAttached=true. Start binds Camera.main. Hold left click to rotate mount on local Z, invoke placeholder noise method, raycast from viewport center and call PipeBolt.TightenBolt(deltaTime,currentSocketSize,this). R is a test-only reattachment shortcut. PopOffSocket guards attached state, hides visual, instantiates physics socket at mount pose, applies (blastDirection+up*.5)*6 impulse and random torque*10. ReattachSocket changes size and restores visual.

## PipeBolt.cs
requiredSocketSize="14mm", tightenDuration=2s, screwDepth=.05m. Cache start local position. TightenBolt rejects already tightened bolt; wrong socket pops off in negative drill forward direction. Otherwise accumulate normalized progress, translate from start to start+local forward*.05, rotate local Z at 360 degrees/s. At completion mark tightened and notify parent FluxPipe.OnBoltSecured. LoosenBolt resets progress, flag and position.

## FluxPipe.cs
DisasterType Earthquake, TornadoVortex, LightningSurge. intactPipeVisual, fracturedPipePrefab, bolts array; pressure=0, pressureBuildRate=10/s, blastRadius=5m; securedBolts count and ruptured flag. Update calculates looseRatio=1-securedBolts/bolts.Length; pressure rises at rate*looseRatio until 100 triggers disaster; all bolts secure drains pressure at half build rate. TriggerDisaster marks ruptured, hides intact visual, spawns fractured prefab, overlaps nearby colliders and pops sockets off drills in outward direction; logs disaster type.

## Setup and Studio implications
Bolt layer and colliders; parent bolts under pipe. Mechanical asset metadata for chuck axis, socket sizes, interchangeable socket prefabs, bolt insertion axis/depth, rest pose and fracture variants. Hold left click to drill; R only for prototype testing.

## Review notes
- All three scripts are local MonoBehaviours, not multiplayer-ready. Server validates equipped tool, socket ownership, range, line of sight and repair progress; use existing interaction, inventory and network spawn contracts.
- Noise method is a placeholder; emit bounded authoritative sound events rather than every frame. Bind owned camera and configurable inputs.
- Reattachment must consume an actual compatible socket, not create duplicates. Preserve part state and pose.
- Loosening does not decrement securedBolts or restore rotation. Derive secured count from unique bolt states; guard empty arrays and zero duration. Use authored local axes and deterministic progress-to-pose mapping.
- Pressure is a simplified gameplay timer, not physical pressure. Integrate existing coolant/flux and disaster solver rather than competing FluxPipe architecture. Disaster enum only changes log text; no distinct disaster effects implemented.
- Deduplicate blast targets, validate damage, synchronize rupture and socket state, pool cosmetic rubble, preserve authoritative collision and navigation.
- Test correct/wrong socket, partial repair, loosen/retighten, simultaneous users, blast detachment, late join and procedural asset import. Full scripts not archived verbatim; interfaces, algorithms and parameters preserved. No production changes or tests.
