# Actual execution evidence

As of 2026-10-08, **no Unity Editor invocation, C# compilation, Unity tests, standalone build, game run or multiplayer session was executed by this implementation session**. Unity Editor and dotnet/csc/mcs were not present in the available execution environment.

## Executed source/repository checks (not gameplay tests)

| Check | Outcome | Exact evidence |
|---|---|---|
| Authenticated GitHub access | PASS | Authenticated login whkoerner; inspected main at 86a0ab473422531a5e2be815390c41fb9999fe51 |
| Existing architecture | PASS | Read nine Astra documents in docs/architecture before implementation |
| Branch push and readback | PASS | feat/phase1a-graybox-foundation exists at f92a840b79e5e254e1d10dfef74388dc6160b6fa |
| Source structure audit via GitHub API | PASS (static only) | Read recursive tree of that commit; 54 tracked files total, 12 authored Unity assets, 21 .meta files; zero authored assets missing a corresponding .meta |
| JSON parsing via GitHub readback | PASS (static only) | All 3 .asmdef files and Packages/manifest.json parsed as valid JSON; required README, AGENTS, ProjectVersion, manifest, scene generator and NOT_RUN are present |
| Clean checkout using container Git | BLOCKED | Git remote access unavailable in execution container (DNS error resolving github.com); GitHub connector branch readback succeeded |

## NOT RUN — these are not implied by static PASS

| Test | Actual status |
|---|---|
| EditMode InteractionRulesTests, 4 NUnit cases | NOT RUN — authored tests only |
| Unity package resolution / assembly compile | NOT RUN — no Unity Editor |
| Generate/open/save graybox | NOT RUN — no Editor |
| Real prop physics and input | NOT RUN — no Unity runtime |
| Windows standalone / IL2CPP | NOT RUN |
| 1/2/3/4-player sessions | NOT RUN — no networking integration |
| Network authority, contested grabbing, disconnect, late join | NOT RUN |
| Facility causality / destruction / Steam voice | NOT RUN — not implemented |

The static JSON/meta check is not a substitute for checking missing Unity references, serialization behavior, renderer settings, compiler errors or gameplay. Update this file only when actual new evidence exists.

## 2026-10-08 — Phase 2 repository-only work
- GitHub live readback: main `86a0ab473422531a5e2be815390c41fb9999fe51`, draft PR #1 at `48cb648205f5230038ffda75a98e702abbd60867` before edits; no Actions runs, issue records or PR review comments found.
- Published the canonical 63-task execution plan, current queue and future-session handoff at `e244878d145cbd2e8208a424e3cb68c7626346f7` (GitHub write returned success).
- Runtime tool probe: `git` exists; Unity Editor and `dotnet` executables were not found. **No Unity import, compilation, scene or player run.**
- Added static validator and Actions workflow as source. Their execution must be recorded only after an actual run; do not mark PASS from code presence.

## Annex hosted Linux standalone, 2026-12-17

[Run 50157693180](https://github.com/whkoerner/Containment-Shift/actions/runs/50157693180) built the saved Annex scene and passed the two-player desktop driver at `c77fe225df15b80339b4f3d7f2204a4655688ee9`. The QA head includes PR #6 head `2dd4eac219d772921af3ba9f27724aae6f4026bb` plus three QA commits. The [driver](https://github.com/whkoerner/Containment-Shift/blob/c77fe225df15b80339b4f3d7f2204a4655688ee9/tools/qa/annex_playtest.py) launches separate processes on loopback. Its passing path requires host and client W movement, distinct owners, two players per peer, host observation of the client within 0.25 m of its sampled destination, Escape suppressing movement, disconnect and rejoin. GitHub listed both annex-linux-player and annex-playtest-evidence artifacts. This entry was verified from run steps and executable assertions, without independently reading the measured distances or rerunning the player. Windows, Resume, host-loss recovery, four peers, WAN, human controls/feel and engineering gameplay remain open.

## 2026-12-19 · Repeatable Pump Annex candidate

P01-M04 follow-on. See the [gameplay handoff](../Vault/Handoffs/Sol-Gameplay-Backbone.md) for exact commits and replay commands. Linux .NET 8.0.419 with NUnit 3.14 passed 39/39 gameplay/procgen tests and 29/29 standalone door/grab rules tests. A disposable procgen/patrol overlay passed 48/48 and matched the canonical 30,000 layout hashes. The first Unity 6000.6.7f1 run passed 68/68 EditMode, compiled Linux and Windows players, and reproduced a still-closing shutter obstruction during Linux restart and the prior Windows package check failure. The [follow-up run](https://github.com/whkoerner/Containment-Shift/actions/runs/50482773135) passed 68/68 EditMode, the scripted Linux solo/timeout/four-player/restart suite, and Windows package verification. Native Windows and human play require separate evidence.
