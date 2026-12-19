---
title: Architecture
project: Containment Shift
---

# Architecture

## Playable Annex

- On [PR #6](https://github.com/whkoerner/Containment-Shift/pull/6), the Unity project is at the repository root. Read `ProjectSettings/ProjectVersion.txt` and the package manifest and lock before opening it. The editor pin at the last checked candidate is **6000.6.7f1**.
- Build the saved `Assets/ContainmentShift/Scenes/Annex_Greybox.unity`. Its scene network manager uses Netcode for GameObjects and Unity Transport. `CoopNetworkDebugUI` provides loopback Host/Join, Resume, and Disconnect. The waiting camera is used until a local player is available.
- `NetworkPlayer.prefab` uses `CoopPlayerMotor`, `CharacterController`, and `OwnerNetworkTransform`. The local owner reads the Input System and drives the avatar. Facility state belongs to the host in the planned architecture.
- The `PlayerMovementSettings` ScriptableObject stores walk speed, sprint speed, jump height, gravity, and mouse sensitivity. The saved Annex tuning is 4 m/s walk, 6 m/s sprint, 1.1 m jump height, -19.62 m/s² gravity, and 0.12 mouse sensitivity. The motor bounds diagonal input and computes initial jump speed as `sqrt(-2 × gravity × jump height)`.

## Planned facility simulation

The [facility simulation design](../docs/architecture/FACILITY_SIMULATION.md) proposes host-side pure C# solvers over typed graphs with stable IDs. ScriptableObjects author definitions that become immutable runtime records. The initial design uses a 10 Hz facility tick, bounded flow and heat transfer, explicit units, and mass/energy accounting. Consult the [networking architecture](../docs/architecture/NETWORKING_ARCHITECTURE.md) for command validation, ownership, and replication. These are design contracts awaiting implementation and validation.

## Procedural generation

`ContainmentShift.ProcGen` (no engine references) generates bounded multi-floor facilities from a 64-bit seed hierarchy: topology, grid layout, interiors, gameplay data, validation, then a canonical manifest. `ContainmentShift.ProcGen.Unity` builds placeholder geometry offline. PR #13 demonstrates host-authoritative static geometry sync in Linux Unity CI. Details in [[ProcGen]].

See [[Decisions]] for the separation of player and facility authority and [[CurrentStatus]] for verified behavior.


## Networked grabbables (Claude, PR #12; Linux CI verified)
`Assets/ContainmentShift/Grab/`: engine-free lease rules, `NetworkedGrabbable` (host body and lease), `NetworkedGrabUser` (local input and prompts), `Annex_GrabTest.unity` builder, `CS_GRAB_AUTOMATION` multi-process tests. Contract D-013. Design notes in [[Handoffs/2026-12-17-claude-grab-procgen-net]].

## Interaction backbone (proposal, not implemented)
Door and grab users duplicate targeting, cursor rule, prompt and E key. Proposed `IInteractable` (Prompt, IsAvailable, MaxDistance, Interact) plus one `LocalInteractor`, with host validation helpers shared. To be agreed with Sol and done after the Windows runs. Details in the handoff above.

## Owner configuration

The engine-free `IProcGenPreferences` exposes rating lookup and subsystem views. The immutable profile and separately hashed calibration are selected once per run. See the [shared contract](https://github.com/whkoerner/Containment-Shift/blob/6fd98ef5a9ca916679ff9d69b8028456102bbd4f/docs/procgen/PROFILE_CONTRACT.md).

## First engineering slice

`CoolingGraph` binds typed power and coolant paths. `CoolingSimulation` accepts validated intents on the host and publishes a coherent immutable snapshot at 10 Hz. `CoolingMissionPlanner` checks two bounded solo plans against the actual validated room graph, control stations, tool rack and extraction. See the [handoff](https://github.com/whkoerner/Containment-Shift/blob/94258b0c0bc0d0cb5fcb3367c98df6022aa30a52/docs/procgen/COOLING_HANDOFF.md) for units, network adapter boundaries, and the isolated Unity bench.

The Unity 6000.6.7f1 Linux bench and 32 EditMode tests are verified in [run 50222692757](https://github.com/whkoerner/Containment-Shift/actions/runs/50222692757). The bench runs a local host rule instance. Integrate physical controls and authoritative snapshots through Claude's NGO adapter and validate player reach and late join on that candidate.

## Local training adapter

[[Handoffs/Astra-Field]] binds the coolant model to generated equipment and room travel. The proposed shared scheduling interface awaits Claude review.


## Pump Annex shift lifecycle candidate

On [[Handoffs/Sol-Gameplay-Backbone]], the existing field scene owns one host-side `ShiftLifecycle`, which drives one `ShiftRun` at a time. The network snapshot carries phase, shift number, coolant readout, timeout, Flux settlement and cooperative quota. Commands include the observed shift number and cooling revision, and the existing manifest, reach and room checks remain in the field adapter. Solo and cooperative hosting use the same scene and engineering rules. Settlement lives in memory for the life of the NGO session.

## Career and run progression (design only)
[[CareerCasinoRoguelike]] extends the existing host-side shift settlement with a versioned career/run ledger, casino transaction, one-time retry/injury state, vehicle entitlement and town transition. Resolve provisional Flux vs Shuntmarks before durable saves. Separate content RNG from casino outcome authority; test interruption and rejoin without duplicate payouts. Reuse NGO and existing solo/host rules; no parallel economy or networking stack.
