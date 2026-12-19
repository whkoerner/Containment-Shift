# Pump Annex gameplay backbone · SOL · December 19, 2026

## Source and ownership

- Gameplay review is [draft #31](https://github.com/whkoerner/Containment-Shift/pull/31), branch `sol/gameplay-backbone`, based on Astra’s [field candidate #24](https://github.com/whkoerner/Containment-Shift/pull/24) at `727456dc066127ce76f745612f182e40f8cec5e2`.
- Gameplay lifecycle commit `6e267c5b160c6d935401619125ffd76572583e77`. Retest candidate `73ba3f8eabcafe75e9ee81d347e09c129bada8b7` adds a shutter-pose gate and connected-crew restart coverage. Root project, Unity 6000.6.7f1, NGO 2.13.3, Unity Transport 2.6.0, Input System 1.20.1.
- The gameplay vault is based on [#30](https://github.com/whkoerner/Containment-Shift/pull/30) at `70c8c696129e26c75a4070c9664a27c1287c4089`. Claude’s current [#19](https://github.com/whkoerner/Containment-Shift/pull/19) at `a899e8eed6c9dae347c2e15ac0267447c6eea8c3` contains the latest separate Workforce history and installed Studio handoff.
- Existing SOL checkpoints remain independent. Service routing is [#27 at a7e5e75](https://github.com/whkoerner/Containment-Shift/commit/a7e5e75a1edb7c878916e1b1b605de066f8fdeb9) and Excavation/destruction is [#29 at bba08a8](https://github.com/whkoerner/Containment-Shift/commit/bba08a81cbaad4185698989a725283d6ff701722). [Astra’s patrol #26](https://github.com/whkoerner/Containment-Shift/pull/26) remains an independent candidate.

## Playable path in the candidate

Open the root project and use **Tools → Containment Shift → Open first-person shift**, then Play. The existing field builder assembles seed `0x666A5A7A22C32BCF` (site index 31). Select **Start Solo** or **Host Crew**. Join from a second process with **Join Local Host**. The host uses **R** to start in the airlock. **E** at the shutter opens the route.

The main leaks and can trip the process. The HUD reports heat, flow, spill, alarms and time remaining. At the manifold, **1** bypasses the leak. For a full repair, toggle kit navigation with **K**, collect the shared kit at the rack with **R**, then use **2**, **3**, and **4** at the manifold to isolate, patch, and reopen. Restore power if needed, wait for the heat to drop, and press **R** at the gauge to reset a trip. If the process was never tripped, valid cooling allows extraction directly. Reach the green beacon and press **R**. The host can prepare another shift with **R** from the result screen. **Esc** opens local session controls while the host clock keeps running.

## Interfaces and implementation

| Component | Contract |
| --- | --- |
| `ShiftLifecycle` | Pure C# single-writer lifecycle. Takes an existing `ShiftRun`. `TryBegin`, `Operate`, `Tick`, `TryExtract`, and `TryPrepareNext` gate phase transitions. Success settles once. Failure pays zero. |
| `FieldShift` and `ShiftReading` | NGO server binds generated equipment by manifest identity and checks sender, shift, revision, room, reach and line of sight. The same replicated state provides terminal result and progress to connected and rejoining peers. |
| `NetworkedDoor` and `NetworkedGrabbable` | Field-specific phase gates and host reset entry points restore authored pose and invalidate old revisions. Standalone door and grab test scenes keep their existing default eligibility. |
| `CoopPlayerMotor` | The local owner returns to the existing entry spawn when the authoritative shift number changes. Resets look pitch and fall velocity through the existing owner transform. |
| Settlement | 100 Flux for stable extraction, 50 for repairing the main, and up to 25 for limiting coolant loss. Cooperative quota is 250 across three shifts. A session bank carries forward across contracts, including a quota miss. Solo uses the same engineering payouts without quota. |

The networked facility, generated station IDs, coolant planner, alarms, kit rules, doors, grab leases and movement all come from the field baseline. The candidate adds no networking service, scheduler, render pipeline or runtime package.

### Research applied

Reviewed the 77-entry [Technical Research Inbox at 272045f](https://github.com/whkoerner/Containment-Shift/tree/272045fafe58dfbd999cdade8865fa786080e28b/docs/technical-research-inbox), the integrated workflow, the Creative Development and Production Bible, and the [earlier Undertow handoff](https://github.com/whkoerner/Containment-Shift/blob/f972dbcf5cf177c9db20c4e3b07f2d3ac3218df5/docs/design/ENGINEERING_SHIFTS.md). Session and airlock concepts came from Game Loop and Scene Orchestration, Unified Multiplayer Sessions, Solo Containment Roguelike, and Safe Room Hub and Persistent Gear. Timed terminal outcomes, quota and leak-sensitive payout came from Shift Pacing and Evacuation, Flux Quota and Elevator Extraction, and Contained Flux Currency. Field readout and pause behavior follow the Minimal HUD and Pause/Mic/Pressure Board notes. The field adapter reuses the repository models and apply checks. Flux represents a provisional payout in this candidate. The proposed Shuntmarks ledger and physical tank-sale loop remain open design work.

## Asset handoff for this site

Use the [existing module and collision contract](../../docs/architecture/PROCGEN_ASSET_INTERFACE.md). The values below describe the generated field scene and its current interaction bindings.

| Asset | Runtime fit |
| --- | --- |
| Crew avatar | Preserve the 1.8 m tall, 0.30 m radius CharacterController and the 1.6 m eye offset. Keep the view pivot and collision on the player rig. Mount cosmetic meshes beneath the gameplay root. |
| Entry shutter | Preserve the 2.0 by 2.2 m opening and existing 1.96 by 2.14 by 0.10 m leaf. Author the leaf as a child of the hinge. Its controller uses a -90° opening direction. Check the entire swing against the airlock and the approach grid. |
| Manifold, gauge, breaker and kit rack | Keep colliders inside the generated footprint. The current blocks are 1.2 m tall and use 90% of their assigned X/Z footprint. Face each interaction marker toward its free access cell. Author gauge needle, manifold handle and breaker lever as independently driven parts. |
| Salvage | The field uses a 0.42 m cube and 3 kg Rigidbody for the placeholder. Centre the root near the mass centre, keep collision simple, and retain the scene’s NGO transform, body and grab behavior. |
| Extraction marker | Preserve the accessible collider at the generated room centre. Its present dimensions are 0.65 by 1.6 by 0.65 m. Leave surrounding player access clear. |
| Room shells and services | Preserve the 1 m grid, +Y up and +Z forward in Unity, 0.20 m slab, and manifest opening and access geometry. Use distinct asset-local mount and connector transforms, with clearance checked against doors and routes. |
| Presentation | Bind material, audio and particle cues to the replicated coolant measurement or the accepted change. Keep visual liquid and fracture fragments separate from authoritative colliders and fluid accounting. |

For a first creature socket/animation contract, Astra should supply the accepted gameplay footprint, sensory origin, proximity/contact rules and turn/attack timing from the patrol adapter before Claude fits a rig. The drill and modular sockets likewise require an accepted equip and tool-intent contract before setting attachment names.

## Verification

- Debian/Linux, .NET SDK 8.0.419, NUnit 3.14. From the root, run `dotnet run --project tools/procgen/tests -c Release -p:NUnitDll=/absolute/path/to/nunit.framework.dll`. **39 passed**, including two new lifecycle tests covering preparation gating, invalid and stale actions, repeat settlement, timeout, quota achieved/missed, and reset. Existing fixed-site route, seed determinism, and one-million-tick conservation tests passed.
- Existing door/grab model suite independently compiled and ran under .NET/NUnit in a temporary project. **29 passed**, including arbitration, replay, range and motion.
- **48 passed** in an isolated engine-free compatibility overlay adding source and tests from `sol/worldgen-destruction` at `bba08a8` and `astra/sound-response` at `ad27bde`. This checks domain compatibility. The overlay was never merged, and it does not exercise runtime entity, damage or service-binding behavior.
- The overlay’s three default archetypes regenerated **30,000/30,000 valid** layouts without fallbacks or sampled replay/round-trip mismatches, at the prior hash-file digest `941021435675e54c6897209c2962535112a053682ec3f20ea2409fb0899259ce`. All **1,000/1,000** Excavation layouts validated, and seed 1 replayed the inspection-panel shortcut with extraction still accessible. Use the commands in [[Handoffs/Sol-WorldGen-Destruction]] and the same overlay.
- [Initial Field Shift validation run](https://github.com/whkoerner/Containment-Shift/actions/runs/50481969050) compiled the project in Unity 6000.6.7f1 on Linux and passed **68/68 EditMode** tests. The standalone Linux and Windows cross-build steps passed. The Linux solo player successfully walked the route, grabbed and threw salvage, recovered through bypass, and extracted. On restart, the CharacterController trace `FIELD blocked (-2.41, 0.08, -2.50) to (-1.50, 0.00, -2.50)` captured the still-closing entry shutter obstructing the second route. The retest candidate requires the shutter to reach its closed pose before starting. The Windows package-layout step also failed, matching the same failure at the Astra baseline. The retest candidate configures the build output path and verifies the package under runner ownership.
- [Retest at 73ba3f8](https://github.com/whkoerner/Containment-Shift/actions/runs/50482773135) passed **68/68 Unity EditMode** and the standalone Linux smoke suite. The suite covered a local-only solo bypass and restart, timeout failure, and a four-process crew repair with disconnect/rejoin, synchronized settlement, and return to an active second shift. The shutter-pose check prevented the initial restart obstruction.
- The Windows cross-build and package gate passed. [FieldShift-Windows-development.zip](https://github.com/whkoerner/Containment-Shift/actions/runs/50482773135/artifacts/17307807191) contains the EXE, Unity player data, instructions, and the expected `73ba3f8eabcafe75e9ee81d347e09c129bada8b7` commit receipt. Verified its ZIP contents and GitHub SHA-256 (`16b069769d4e7ec54543d72a43cfa61edf09fcb0857aeaa7f9998d8530f366ff`). Native Windows execution is pending.
- Human keyboard and mouse play, real Windows runtime, Internet transport, long-session endurance and impaired network behavior need separate evidence.

## Remaining integration and next owners

- **Astra** — Review #31 against #24. Run a human host and peer through the phase HUD, repair and extraction, then rejoin during the next shift. Lead integration of #26’s patrol brain with authoritative gameplay noise, legible pursuit and health/contact behavior. Its current `FieldPatrol` partial defines a despawn override that must be reconciled with `FieldShift` cleanup. Preserve a sound-only alternative to voice. The field still trusts owner-driven movement. The current extraction policy is one eligible engineer at the beacon settling the crew, with no per-player egress or survival resolution.
- **SOL** — Bind repeatable coolant objectives to versioned facility manifests while applying the existing route and physical capsule gates. Exercise #27 service routing and #29 damage in an isolated playable site first. Keep layout and future encounter streams independent. Define durable reward records, save migration and host authority once session transitions are confirmed. The current candidate resets one fixed facility, uses a team kit, and has no persistent save, socket tools, per-player health or entity damage.
- **Claude** — Replace the placeholder valve, breaker, gauge, rack and extraction marker using the existing [asset interface](../../docs/architecture/PROCGEN_ASSET_INTERFACE.md) and [service routing contract](https://github.com/whkoerner/Containment-Shift/blob/a7e5e75a1edb7c878916e1b1b605de066f8fdeb9/docs/procgen/SERVICE_ROUTING.md). Retain cell-centered mounting, clear access cells, measured dimensions, collider reach and Blender-to-Unity axis conventions. Keep pivots, replaceable tool sockets and attachment mounts in asset metadata. Use the field collision regression before replacing any blocker. No Studio pipeline changes are required for review of this checkpoint.

Keep the established queue and drafts separate until integration and owner playtest. A requirements-level list of advanced systems belongs in the existing integrated workflow and task catalog.
