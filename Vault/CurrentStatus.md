---
title: Current Status
project: Containment Shift
updated: 2026-12-17 (Claude section added 16:40 PT)
task: P01-M01-T04
---

# Current Status

**P01-M01-T04 · Windows Annex movement and session controls · Pending Windows run**

- The saved Annex scene and player prefab are in [session-controls PR #6](https://github.com/whkoerner/Containment-Shift/pull/6). Last verified PR head: `2dd4eac219d772921af3ba9f27724aae6f4026bb`. Check the live head before building.
- [Linux run 50157693180](https://github.com/whkoerner/Containment-Shift/actions/runs/50157693180) passed at `c77fe225df15b80339b4f3d7f2204a4655688ee9`. The two processes started and joined, each owner moved, the host observed the client's movement, Escape suppressed client movement, and the client disconnected and rejoined. Resume and full host restart still need runtime evidence.
- No matching Windows artifact or Windows playtest runner was available during the hosted check. The next step is a fresh local Codex session on a Windows desktop with the pinned Unity Editor, activated through Unity Hub.
- Build the saved scene and launch two separate Windows players. Check Host/Join, each owner's movement after Join, Escape suppressing movement, Resume restoring it, and disconnecting both players before hosting and joining a fresh session. Keep the exact SHA, expected and actual results, and separate host/client logs.
- Windows validation owns reproduced movement and session blockers. The networked door is a separate task, P01-M03-T06. Flag any changed shared contract in the handoff.

See the [active queue](../docs/CURRENT_TASKS.md), [test plan](../docs/TEST_PLAN.md), and [evidence record](../docs/TEST_RESULTS.md). See [[Architecture]] and [[Decisions]] for the current contracts.


## Claude update, 2026-12-17 16:40 PT (T06 door and Gate A support)

**Owner decisions accepted** (see [[Decisions]] D-006..D-010): keep NGO and Unity 6000.6.7f1 for Gate A; host-authoritative critical state; owner-driven movement accepted as technical debt (TD-001); UDP loopback proxy accepted for simulated impairment.

**Branches and PRs (all draft, none merged):**
- [PR #9](https://github.com/whkoerner/Containment-Shift/pull/9) `claude/annex-networked-door`, base `fix/annex-session-controls` (`2dd4eac`). Door, scene builder, 12 rules tests, scripted validation, impairment proxy. Head moves; read the live head.
- [PR #10](https://github.com/whkoerner/Containment-Shift/pull/10) `claude/vault-t06-handoff`, base `docs/annex-obsidian-vault`. Docs only.

**Executed so far (cloud sandbox, not Windows, not Unity):** 12 rules tests under plain .NET: PASS. Proxy self-test against a UDP echo, 3 tests: PASS. Stub compile of the Unity-facing door code, with and without the automation define: PASS (syntax and types only).

**NOT RUN:** everything that needs Unity or Windows: the T04 baseline, Unity compile, 12 EditMode tests in Unity, door scene generation, Windows builds, two-process and four-process runs, late join, range and obstruction rejection in play, impairment against real Unity Transport traffic, the PowerShell runner itself, grab and release (T07 not started on the repo).

**Blocker:** the laptop's "Turn on computer use?" dialog is unanswered, so Unity cannot be driven. Isolated clones exist on the laptop under `ContainmentShift-Unity\_cs-validation\` (`baseline-pr6`, `door-t06`).

**Gate A acceptance, honest status** (from `docs/architecture/FIRST_VERTICAL_SLICE.md`): **NOT COMPLETE.**
| Criterion | Status |
|---|---|
| Grey room, capsule motor, door, 12 props, grabbing, diagnostics | Room and motor exist; door written, unrun; props/grabbing (T07) not started; diagnostics = door log lines only |
| Host + 1 and host + 3 remote processes, standalone Windows build | NOT RUN |
| Profiles: LAN, 100 ms/20 ms/1%, 200 ms/40 ms/3%, 500 ms stall, per client | Tooling written (proxy, runner profiles); NOT RUN; stall not wired in runner |
| Grab/release/throw x100, same-tick contention, disconnect while holding | Not built |
| p95 reconciliation <0.15 m | NOT APPLICABLE until server-checked movement exists (TD-001) |
| Zero duplicate holders/inventory; no divergent collision | Door duplicate protection unit-tested only |
| IL2CPP build | NOT RUN |

**Next executable tasks:** (1) enable computer use, then T04 baseline in `baseline-pr6`; (2) door validation in `door-t06` with `tools\validation\Invoke-DoorValidation.ps1` (`-Players 2`, then `4`, then `-Profile moderate|high`); (3) Sol: T07 model, then Claude builds its Unity-facing components.

**For Sol:** no shared file was changed. Proposed shared edits (door prompt wiring, test scene) are in `docs/door-t06/HANDOFF.md` on PR #9. The door test scene builder edits `EditorBuildSettings.asset` when "Add to Build Settings" is used; do not commit that.


## Claude update, 2026-12-17 17:00 PT (procedural generation)
- New owner directive recorded in [[ProcGen]] and D-011.
- [PR #11](https://github.com/whkoerner/Containment-Shift/pull/11) `claude/procgen-foundation` (draft, base `fix/annex-session-controls`, commit `f3da4bf`): seed hierarchy, generator, validator, manifest, metrics, Unity demo.
- Executed (plain .NET, not Unity): 19 tests pass; 30,000-seed sweep all valid and deterministic. Unity, demo scene and IL2CPP: NOT RUN.
- Next executable ProcGen task: run its EditMode tests and the hash diff in Unity on the laptop (same blocker: computer use is off).
