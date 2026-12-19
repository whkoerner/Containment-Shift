# Cooperative horror entity mechanics
Owner-supplied research, condensed implementation notes; not compiled or tested. NGO candidate architecture. Inspirations are design references, not approved roster.

## LootHoarderEntity
Inspired by Lethal Company hoarding bug. Server-only Update; NetworkVariable<HoarderState> with Scavenging, ReturningToNest, EnragedChase. NavMeshAgent, clawHoldPoint, nestLocation, lootLayer. Detect loot via OverlapSphere radius 15; select random collider; approach at 3.2; pick up within 1.4 using NetworkObject and kinematic Rigidbody; parent to claw; return to nest and drop within 1.8. Territorial radius 4.5; intruder causes drop and rage chase at 6.2. References MultiplayerGazeEntity.ActivePlayerCameras.
Review: use authoritative inventory reservation and network parenting APIs, not arbitrary Transform.SetParent; check stash occupancy and theft (not actually implemented), exclude deposited/held loot, handle disconnect and despawn, rage recovery and reachable paths.

## PhysicsTetherEntity
Inspired by R.E.P.O. Server-only nearest-player pursuit at 4.6; grabRange 2.2; acquire victim Rigidbody from parent; retreat to retreatPoint at speed 3; pullForce 28 via ForceMode.Acceleration toward entity; release beyond breakFreeDistance 5.5. Intended teammate rescue and heavy fragile loot interactions.
Review: example implements constant acceleration, not spring tether; use physics tick and authoritative movement contract (CharacterController players may not have Rigidbody); validate line of sight, obstruction, cooldown, release conditions, teammate rescue and network ownership. Heavy loot behavior not implemented.

## CameraReactiveEntity
Inspired by Content Warning. Server-owned NetworkVariable<float> exposureMeter; increase .65/s while filmed, decay .25/s otherwise; rage threshold .7; calm speed 1.8, rage 7.5. Check active player cameras within 16m and 28-degree angle with raycast; remember filming player and chase.
Review: active camera does not establish actual filming or flashlight state; use authoritative equipment state and view poses, explicit occlusion mask, multiple observers, hysteresis and bounded replication frequency.

## BehavioralDoppelganger
Inspired by Mimesis / Masked. Server-only; isolationRadius 9, attackDistance 1.6; find first player with no teammate within radius; chase at 6.5. Otherwise follow first player at 3.5 if farther than 4m, stop nearby, rotate toward target, randomly toggle Animator IsCrouching every .6–2.2s.
Review: random crouch is not actual behavioral imitation; attackDistance unused, no attack implementation. Use validated gameplay gesture events and bounded replay, authoritative player registry, connected-space isolation, suspicion/commitment states, cooldown and target selection. No voice recording required.

## Shared integration
All four examples rely on the earlier static camera registry; replace with existing authoritative living-player registry and replicated view poses for dedicated servers. Validate NGO package, NavMesh readiness, lifecycle, late join, physics authority, ownership and multiplayer tests. Preserve original game identity; avoid copying protected assets.
