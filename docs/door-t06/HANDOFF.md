# P01-M03-T06 · Synchronize one door — handoff

| Field | Value |
|---|---|
| Player objective | Either player opens or closes one door; both see the same door; a late joiner sees the current state. |
| Owner | Claude (Sonnet 5.5 session), parallel implementer. Sol owns Windows validation and the shared Annex scene, player prefab, movement and session controls. |
| Repository / base | `whkoerner/Containment-Shift`, base `2dd4eac219d772921af3ba9f27724aae6f4026bb` = live head of PR #6 (`fix/annex-session-controls`), confirmed with `git ls-remote` on 2026-12-17 ~21:25 UTC. |
| Branch | `claude/annex-networked-door` (local; see "Delivery"). |
| Coordination read | PR #7 (`5ad9ecc`, docs only, based on `main`): `AGENTS.md`, `docs/AI_WORKFORCE.md`, `docs/CURRENT_TASKS.md`, `docs/DECISIONS.md`, `docs/PROJECT_EXECUTION_PLAN.md` (T06 acceptance) read from git. PR descriptions and comments could not be read: the GitHub API was not enabled for this session. |

## What was built

A door whose open/closed state is owned by the host (NGO 2.13.3, the existing stack; nothing new installed).

1. A player aims at the door and presses **E** (`NetworkedDoorUser`, local only).
2. `NetworkedDoor.RequestToggle()` sends the revision the player last saw to the host (`[Rpc(SendTo.Server)]`; the host calls the same handler directly).
3. The host validates in `DoorModel.TryToggle`: sender has a player, revision is current, 0.35 s cooldown, range (2.5 m + 1.0 m latency tolerance, measured eye to nearest point on the door's colliders), line of sight (a teammate never blocks).
4. Only on success the host writes `NetworkVariable<DoorState>` (`IsOpen`, `Revision`). Every peer renders that value; nothing opens a door locally. Late joiners receive the variable on spawn and snap to the current pose.

Two simultaneous requests carry the same revision, so exactly one is accepted and the other is dropped as stale. A repeated or replayed request can never apply twice.

## Files (all new; no shared file edited)

| Path | Purpose |
|---|---|
| `Assets/ContainmentShift/Door/Rules/DoorModel.cs` + `ContainmentShift.Door.Rules.asmdef` | Engine-free host rules and state. |
| `Assets/ContainmentShift/Door/NetworkedDoor.cs` | `NetworkBehaviour`, replicated `DoorState`, request RPC, host validation, hinge animation, one `[Door]` log line per state change. |
| `Assets/ContainmentShift/Door/NetworkedDoorUser.cs` | Local aim, prompt, E key, corner readout (`DOOR OPEN rev N`). Lives in the scene, not on the player prefab. |
| `Assets/ContainmentShift/Door/Editor/NetworkedDoorTestSceneBuilder.cs` | Builds the isolated scene `Annex_DoorTest.unity`. Never overwrites. |
| `Assets/ContainmentShift/Door/Tests/DoorModelTests.cs` + asmdef | 12 EditMode tests. |
| `docs/door-t06/harness/` | Runs the same tests with plain `dotnet`, no Unity. |
| `.meta` files | New GUIDs for the new files and folders. |

Reuse: the hinge pose logic follows the nested prototype's `PrototypeDoor` (this repo, `main`). `CoopNetworkDebugUI` and `NetworkPlayer.prefab` are reused unmodified by the scene builder. The player prefab's camera pivot height (1.6 m) is mirrored in `eyeHeight`.

Third-party code or assets: **none added.** NGO 2.13.3 (already in the manifest) is licensed under the Unity Companion License for Unity-dependent projects (the package's `LICENSE.md`). The license text is authoritative; confirm commercial terms before shipping.

## Evidence

| Check | Result | Kind |
|---|---|---|
| `DoorModelTests` (12 tests, including 200,000-step four-player fuzz) | **12 passed, 0 failed**, 2026-12-17T21:30Z, .NET 8.0.134 on Linux, NUnit 2.6.3 | Automated, engine-free. Not the Unity Test Runner. |
| Speed | 10,000,000 `TryToggle` calls in 291 ms (~29 ns/call) | Measured, same run. |
| Compile of `NetworkedDoor`, `NetworkedDoorUser`, builder against hand-written API stubs | Build succeeded, 0 warnings, 0 errors | Syntax and type check only. The stubs are my own; this does not prove the real Unity or NGO APIs behave as assumed. |
| NGO API names and signatures (`Rpc`, `RpcInvokePermission`, `RpcParams.Receive.SenderClientId`, `NetworkVariable`, `ConnectedClients`, `ServerTime`, `PlayerObject`, `IsPlayerObject`, `GlobalObjectIdHash`) | Matched against NGO v2.13.3 source | Static reading. |

**Not run (no Unity Editor in this environment, and no linked GitHub account):** Unity import and compile, EditMode runner, scene generation, Play Mode, two-process Host/Join, late join, contention, disconnect, any screenshot. Everything below "unverified" is exactly that.

## Defects found and fixed while building

1. Test bug: the cooldown boundary check used `100.35 - 100 = 0.3499…`, which is below 0.35 in floating point. Rewritten with exact binary values (0.5 s gap).
2. Design bug (found in review, fixed before commit): the host measured range to the panel's centre, but the player aims at its surface. A corner hit at 2.5 m could be ~4.1 m from the centre and be rejected. The host now measures to the nearest point on the door's colliders.

## Unverified behavior (check these first)

- Both asmdefs and all three Unity-facing scripts compile in 6000.6.7f1.
- `[Rpc(SendTo.Server)]` on a private method works through NGO's code generation; a request from a client reaches the host with the right `SenderClientId`.
- `NetworkVariable<DoorState>` is already populated in `OnNetworkSpawn` on a late joiner (the pose snap relies on it; if not, the door animates once from closed).
- The scene builder yields a non-zero `GlobalObjectIdHash` on the door (it saves, reopens and saves again, then logs the hash or an error).
- The in-scene NetworkObject spawns and syncs when the scene is not in Build Settings (see step 5).
- Range and line-of-sight tuning (the host's copy of a remote player lags by network delay; the 1.0 m tolerance is a guess).
- The door sweeping through a player standing in its path; swing direction (`openingDegrees = -95`, away from players).
- Prompt gating uses `Cursor.lockState == Locked`. If Sol changes how controls are captured, switch to `CoopPlayerMotor.ControlsCaptured`.
- The host trusts the owner-authoritative player position (`OwnerNetworkTransform`), so a modified client could teleport itself next to a door. Same limitation as the existing avatar.

## Integration steps for Sol

1. Branch from PR #6 head (`2dd4eac`), apply `claude-annex-networked-door.patch` (`git am`) or merge `claude/annex-networked-door`.
2. Open the project in Unity 6000.6.7f1. Console must show no compile errors. Record any.
3. Test Runner ▸ EditMode ▸ `ContainmentShift.Door.Tests`: expect 12 passed.
4. **Tools ▸ Containment Shift ▸ Door Test ▸ Create Networked Door Test Scene.** Expect the log "Door test scene ready … GlobalObjectIdHash N" and `Assets/ContainmentShift/Scenes/Annex_DoorTest.unity`. If it logs the hash error, open the scene, select `Networked Door`, change and undo any value, save.
5. Two-process run needs the scene in the build. Either build it alone with the existing script, passing `-csScene Assets/ContainmentShift/Scenes/Annex_DoorTest.unity` to `ContainmentShiftAgentVerification.Build` (no shared setting touched), or run **Door Test ▸ Add Door Test Scene To Build Settings**, which edits the shared `EditorBuildSettings.asset`; do not commit that change.
6. Manual wiring if you do not use the builder: the door object needs `NetworkObject` + `NetworkedDoor` (`hinge` = the door root, `interactionPoint` = the panel) with a child cube panel (BoxCollider). One empty object with `NetworkedDoorUser` (`hudDoor` = the door). Nothing goes on the player prefab. The scene needs a `NetworkManager` set up like `Annex_Greybox`.
7. Play. Spawn is at z = 0; the door is at z = 6, x −1..1. Walk forward about 4 m, aim at the panel, press **E**.
8. Acceptance (from the plan), compare the `[Door]` log lines of both processes by `rev`:
   - Host presses: both logs show `open=True rev=1`; the client's window shows the same door and `DOOR OPEN rev 1`.
   - Client presses: same, the other direction.
   - Both press within one tick: one revision increment; one `[Door] reject … reason=StaleRevision` (or `TooSoon`) in the host log.
   - Late join: host opens the door, then a client joins: its first lines read `[Door] spawned … open=True rev=1` and the door is already open.
   - Out of range or behind a wall: `reject … OutOfRange` / `Obstructed`, no state change.
   - Disconnect and restart (Disconnect, then Start Solo / Host): door returns to closed, rev 0.
9. Not covered and still required by the Gate A row: four processes and impaired-network behavior.

## Proposed edits to shared files (not made)

- `docs/PROJECT_EXECUTION_PLAN.md` / `docs/CURRENT_TASKS.md`: T06 status `IMPLEMENTED — UNVERIFIED` until step 8 passes.
- `docs/TEST_RESULTS.md`: add the 12-test .NET result above, labelled engine-free, and Sol's Unity results once run.
- `THIRD_PARTY_NOTICES.md`: no entry needed (nothing imported). Optionally note NGO 2.13.3, Unity Companion License.

## Delivery

No GitHub account was linked to this session, so the branch could not be pushed and no draft PR was opened. The commit is delivered as `claude-annex-networked-door.patch`. Open the PR against `fix/annex-session-controls` (PR #6) and leave merging to the integration lead.
