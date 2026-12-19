# Chrono-Flux anomalies and cooperative choices
Owner-supplied creative research; candidate mechanics, not implemented or tested.

## Space-time leak anomalies
- Chrono-Stasis Bubbles: glowing violet distortion spheres around burst pipes; slow movement, jumping and voice pitch inside while monsters outside retain normal speed.
- Non-Euclidean Hallway Loops: unstable doorway returns player to corridor entrance; escape by walking backward or switching flashlight off to unobserve the fold.
- Gravity-Shear Rooms: ruptured damper tilts gravity 90 degrees or inverts it; tools, rubble and players slide onto walls while surface-crawling entities adapt.
- Temporal Flashbacks: translucent replay of squad actions in hallway 60 seconds earlier; occasional false teammate ghost leads toward a trap.

## Flux-themed entities
- Flux Leech: translucent veined parasite attaches to charged GoalTank dampers and drains charge from 100% toward 40% before disaster; flashlight or wrench dislodges it.
- Phase-Shifter: invisible in ordinary light; revealed by handheld radar pulse (Q) or refracted sight-glass glow.
- Echo Mimic: repeats player's last sentence five seconds later from adjacent vent, with matching footsteps.

## Cooperative choices
- Manual Valve Overdrive: hold emergency bypass lever to route flux despite burst pipe; operator immobilized and takes radiation/shock damage while teammates protect them.
- Shift Black Box / Data Cores: optional telemetry cores ejected by overloaded dampers between waves; extract for bonus company credits and next-shift upgrades. Carrying live core distorts compass and attracts anomalies.
- Bulkhead Quarantine Sacrifices: close containment bulkhead from hallway terminal to protect structural integrity while potentially trapping teammate; alternate vent rescue route.

## Technical review notes
- Unity Time.timeScale is process-global, not local to a bubble. Implement server-authoritative per-actor movement/physics modifiers and local audiovisual effects; preserve input, networking and recovery.
- Hallway loops need authoritative teleport, collision clearance, cooldown, stable topology and reliable escape clues. Avoid softlocks.
- Gravity shear requires local gravity forces and compatible character movement, camera orientation, navigation and ragdoll contracts; do not change global gravity.
- Ghost replays can use bounded gameplay pose/event buffers, not recordings of screens or raw voice. Clearly distinguish cosmetic echoes from authoritative actors.
- Voice echo requires explicit opt-in, mute/withdrawal controls, short-lived buffers and fictional alternatives.
- Leech drain should use actual damper energy/flow solver; phase visibility must coordinate server-approved detection and client presentation.
- Bypass, core rewards and quarantine require validated interactions, bounded costs, authoritative state and reachable rescue/extraction paths.
- Reconcile with Creative Bible, existing coolant, procedural generation, entity and mission contracts. No code supplied or implemented in this submission.
