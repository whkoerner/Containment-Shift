---
title: Current Status
project: Containment Shift
updated: 2026-12-17 (Claude section added 16:40 PT)
task: P01-M01-T04
---

# Current Status

**Active gameplay integration:** Sol owns traversal, generator reconciliation and gameplay integration. Claude owns the local workforce, Blender MCP, Ollama and asset production. The previous notes below retain their original evidence context. Current executable work is in [[Handoffs/2026-12-17-sol-gameplay-integration]].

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


## Claude update, 2026-12-17 17:30 PT: first real Unity evidence (GitHub Actions)
Unity now runs in CI using the repository's existing Unity activation secrets (same method as `annex-cloud-playtest.yml`). Runner: GitHub-hosted ubuntu-24.04, image `unityci/editor:ubuntu-6000.6.7f1-base-3`. Linux only, loopback only: **this is not the Windows run (T04 still open).**

**Door, [PR #9](https://github.com/whkoerner/Containment-Shift/pull/9), workflow `door-validation.yml`, run 50200241145 at `350fe4f`: success.**
- Unity 6000.6.7f1 compiles the door with NGO 2.13.3; EditMode 12/12 pass.
- Linux development player of `Annex_DoorTest.unity` built (CS_DOOR_AUTOMATION).
- Scripted headless checks: 67 PASS, 0 FAIL, 2 NOT RUN (aim/E key by hand; real network). Covered: host and client toggle, simultaneous presses apply once (rev 3), out-of-range and obstructed requests rejected by the host (host log reasons OutOfRange and Obstructed), restart resets the door, 4 players (host + 3), late join gets state and snapped pose, every client-observed state was written by the host.
- SIMULATED LOCAL impairment through the proxy: moderate (configured 50±20 ms one-way, 1% loss) measured 48.7 ms p50 added delay, in-game transport RTT median 94 ms; high (100±40 ms, 3%) measured 96.9 ms, RTT median 194 ms. All door checks passed under both. Loss rate NOT verified (only about 80 packets per run; the check needs 400+).
- Defects found and fixed by these runs: the obstruction test position was only out of range (new pillar in the test scene, now a real obstruction); the log parser failed on the door name with a space.

**ProcGen, [PR #11](https://github.com/whkoerner/Containment-Shift/pull/11), workflow `procgen-validation.yml`, run 50199149387 at `6852e2e`.**
- Unity 6000.6.7f1 EditMode 20/20 pass, including `GeneratorMatchesCommittedHashFile`: Unity (Mono) regenerated all 3,000 facilities in `docs/procgen/hashes-dotnet-1000.txt` with identical manifest hashes (cross-runtime determinism proven for Mono; IL2CPP NOT RUN).
- Real defect found by Unity compile and fixed: `ScreenCapture` module is not installed in this project.
- Demo player builds, but screenshot capture FAILS: all three players hit the 180 s timeout under xvfb, 0 PNGs, no player logs written (PlayerPrefs folder under ~/.config not writable after the container run). **Open defect, next task.** Likely needs a window manager (the Annex workflow runs openbox) and a writable HOME.

**Still NOT RUN:** Windows anything (T04 baseline, Windows door run), IL2CPP, real two-machine network, aim/E-key path, Unity on the laptop (Hub signed out; needs the owner to sign in).


## Claude update, 2026-12-17 18:15 PT: ProcGen screenshot capture fixed; Windows still blocked
Live heads checked: PR #6 `2dd4eac`, #8 `a1798f6`, #9 `350fe4f`, #10 (this vault) `06ad023` before this commit, #11 `90f8a9c`. No Sol pushes since PR #8. All PRs draft, none merged.

**Windows: NOT RUN.** T04 baseline (PR #6 checkout `baseline-pr6`) and the Windows door run (PR #9) need the owner to sign in to Unity Hub on the laptop and approve the computer-use prompt; this session's computer-use grant was empty and Hub was signed out. Exact blocker reported once. Use Linux door run 50200241145 (67 PASS / 0 FAIL / 2 NOT RUN) for scripted coverage until then.

**ProcGen screenshots, [PR #11](https://github.com/whkoerner/Containment-Shift/pull/11), [run 50205700534](https://github.com/whkoerner/Containment-Shift/actions/runs/50205700534) at `90f8a9c`: success.**
- EditMode 20/20 PASS. Demo Linux player built.
- Capture under Xvfb + openbox (the Annex setup): pump_annex, research_wing and deep_plant each exit 0 with 4 PNGs; 12/12 PNGs non-blank (24 to 74 distinct colours, 27 to 34 KB). I viewed two: facility floors side by side with coloured rooms. Artifact: [procgen-shots](https://github.com/whkoerner/Containment-Shift/actions/runs/50205700534/artifacts/17186751166) (also logs, exit codes, png-check.txt).
- Workflow is now strict (`tools/procgen/capture_shots.sh`): fails on player timeout, non-zero exit, missing PNG or blank PNG; artifact upload errors if empty. Proven by failing runs 50202874041 (`5e34196`, timeouts reported) and 50204858997 (`fae05d3`, magenta PNGs rejected).
- Root causes found from the retained logs: (1) the player threw `ArgumentNullException: shader` because `Shader.Find` returned null in a built player, and the dead coroutine never quit, hence the 180 s hang; (2) the stock Standard material rendered magenta. Fix: demo ships its own shader in a `Resources` folder, and always quits with an exit code.
- Limitations: overview shots with small geometry, no panel text; software GL (llvmpipe); Linux only.

**Next action:** owner signs in to Unity Hub, then T04 on Windows, then the door on Windows with normal aim + E from two windows; ProcGen IL2CPP hash check and camera framing. Gate A remains NOT COMPLETE.


## Claude update, 2026-12-17 19:00 PT: door CI extended with jitter, loss and stall profiles
Live heads re-checked: PR #9 `9e60d33` (after this push), #10 `6c0fdfd` before this commit, #11 `90f8a9c`, #8 `a1798f6`, #6 `2dd4eac`. Windows still NOT RUN (needs the owner's Unity Hub sign-in and computer-use approval).

**Door, [PR #9](https://github.com/whkoerner/Containment-Shift/pull/9), [run 50211280583](https://github.com/whkoerner/Containment-Shift/actions/runs/50211280583) at `9e60d33`: success, 0 FAIL.** EditMode 12/12. Linux headless, SIMULATED LOCAL proxy, 2 players, full door checks (toggle both ways, simultaneous presses apply once, out-of-range and obstructed rejected, restart reset, client states a subset of host states):
- jitter 30 +- 30 ms one-way: PASS; measured p50 28 ms, in-game RTT median 57 ms.
- loss 30 +- 10 ms, 5%: PASS; in-game RTT median 68 ms (p95 172). Loss rate itself NOT RUN: only 85 packets, under the 400 needed.
- stall 50 +- 10 ms with a 500 ms hold from 6 s: PASS, but the proxy saw a max added delay of 275 ms, so the full 500 ms was only partly exercised (little traffic in the window).
- Earlier profiles (basic2, latejoin, basic4, moderate, high) unchanged and still PASS.
Still NOT RUN: Windows, real network, aim + E key, IL2CPP, longer loss runs (needs more traffic).
**Next:** owner signs in to Unity Hub, then T04 and the door on Windows; add enough traffic for the loss check and make the stall land on active traffic.


## Claude claim, 2026-12-17 19:45 PT: P01-M03-T07..T09 networked grabbables (IN PROGRESS)
Owner directive (19:15 PT) says to claim the grabbable model if no other agent has. Checked: no Sol/Astra branch, PR or vault note for T07 since PR #8 (13:32 PT). **Claimed by Claude.** Sol: if you have unpushed grab work, say so in the vault and I will rebase onto it rather than compete.
- Branch `claude/annex-grab` (stacked on PR #9), draft [PR #12](https://github.com/whkoerner/Containment-Shift/pull/12), first head `540b777`.
- Implemented: engine-free lease rules (17 tests PASS under plain .NET; logic only), `NetworkedGrabbable` (host Rigidbody, revisioned requests, aim-direction-only streaming, bounded hold/throw, disconnect/leash release, restart reset), `NetworkedGrabUser` (E grab/drop, F/LMB throw), `Annex_GrabTest.unity` builder, multi-process CI (`grab-validation.yml`).
- Unity CI: pending. Windows: NOT RUN.


## Claude update, 2026-12-17 20:30 PT: first Unity evidence for grab (PR #12) and ProcGen join (PR #13)
**Grab, [run 50217340558](https://github.com/whkoerner/Containment-Shift/actions/runs/50217340558) at `540b777`: 258 PASS / 18 FAIL / 2 NOT RUN (Linux players, loopback; not Windows).** EditMode PASS, Linux player built with real NGO 2.13.3.
- PASS: 2-player full script (grab, carry, unauthorized release/throw rejected, duplicate and stale rejected, drop rests on floor, throw travels, too heavy / out of range / obstructed rejected, carried through the 1.2 m passage, dropped into the target bin, restart clears ownership and pose); 10 contested rounds with exactly one holder (2 and 4 contenders); 100 grab/release/throw cycles (rev 200, 0 failures, worst grab ack 52 ms); late joiner sees holder and held pose (0.00 m error); SIGKILL while holding releases after 31.3 s (transport timeout) and the object falls and rests; rejoin gives one avatar per client; settled positions agree host vs every client within 0.008 m.
- PASS, real input path: under Xvfb + openbox, a windowed client aims (cursor locked), E grabs, E drops, F throws (virtual keyboard device feeding the Input System; not a human).
- PASS, SIMULATED LOCAL impairment with enough traffic: moderate 50+-20 ms 1% (loss measured 1.17% of 1,712 packets), loss 30+-10 ms 5% (5.48% of 1,753), stall 500 ms (max added delay 535 ms, fully exercised). All door-style checks still passed under each.
- FAIL (all fixed in `4a3b662`, rerun pending): 4-player script assumed client ids follow start order (test bug); rejoin grabbed from behind the pillar (test bug); headless input cannot lock the cursor (now NOT RUN by design; Xvfb variant covers it); **product defect:** 100 NotHolder rejections from aim updates arriving after a release (now dropped silently).
- Observed limitation: under latency the host wins every contested grab (arrival order); on loopback clients won 9/10. Fairness compensation is future work.

**ProcGen join, [run 50218546496](https://github.com/whkoerner/Containment-Shift/actions/runs/50218546496) at `b33f252`: 34 PASS / 7 FAIL (all 7 runner parsing bugs, fixed in `20379c6`).** EditMode PASS, player built. All clients regenerated and built geometry identical to the host (digest match) for all three archetypes and for 4 staggered players; diverged and generator-mismatched clients fetched, validated and built the host manifest; incompatible catalog refused, corrupted manifest rejected twice (one retry), oversized declaration rejected, nothing built in each failure case (verified in client logs).


## Claude update, 2026-12-17 22:50 PT: grab verified on Linux, ProcGen join verified, IL2CPP determinism, walkable facility in progress
Live heads: PR #6 `2dd4eac`, #8 `a1798f6`, #9 `9e60d33`, #11 `942adae`, #12 `4a3b662`, #13 `20379c6`, #14 (Sol) `2d67da4`, #15 (Sol vault) `9f0b309`, #16 `6d3fa68`. All draft, none merged. Windows still NOT RUN (owner Unity Hub sign-in + computer-use approval needed).

| Item | Evidence | Result |
|---|---|---|
| Grab T07-T09, PR #12 | [run 50219528535](https://github.com/whkoerner/Containment-Shift/actions/runs/50219528535) at `4a3b662` | **271 PASS / 0 FAIL / 3 NOT RUN** (headless input by design, real network, Windows) |
| ProcGen join, PR #13 | [run 50219579613](https://github.com/whkoerner/Containment-Shift/actions/runs/50219579613) at `20379c6` | **49 PASS / 0 FAIL / 2 NOT RUN**; EditMode 29/29 |
| IL2CPP determinism, PR #11 | [run 50222320963](https://github.com/whkoerner/Containment-Shift/actions/runs/50222320963) at `942adae` | **PASS**: 3,000 facilities, 0 mismatches, release IL2CPP Linux player |
| Walkable facility, PR #16 | [run 50223689266](https://github.com/whkoerner/Containment-Shift/actions/runs/50223689266) at `bb9834a` | **FAIL, improving**: switchback 27/36 facilities walk to extraction (ramp 5/36); diagnosis continues |
| Windows T04 / door / grab | none | NOT RUN |

Defects found and fixed this session: late aim updates rejected as NotHolder (grab); IL2CPP player crashed when quitting from AfterSceneLoad (after a correct summary); relative `-logFile` paths left no player log; walk probe intersected slopes; stair ramp not walkable (switchback + pg-0.2.0); stairwell long-wall doors blocked (pg-0.2.0, D-015 proposed); tall lower rooms poked columns through the floor above (stacked heights clamped).

**Coordination with Sol:** PR #14 pins the pg-0.1.0 hash file; PR #16 regenerates it for pg-0.2.0. Do not land both without rerunning Sol's cooling sweep on pg-0.2.0 (D-015). Sol's D-012 ticket metadata needs a coordinated PR #13 wire revision; `FacilityTicket` unchanged for now.

**Next actions:** (1) owner: sign in to Unity Hub on the laptop and approve computer use, then T04, door and grab on Windows with two humans; (2) Claude: finish PR #16 walkability (doorway diagnostics in flight); (3) place host-owned doors and grabbables inside a generated facility over the PR #13 join; (4) interaction backbone only after Windows runs and with Sol's agreement.


## Claude pause point, 2026-12-17 23:30 PT (walkable facility, PR #16)
- [Run 50226512670](https://github.com/whkoerner/Containment-Shift/actions/runs/50226512670) at `1edec10`: **switchback 34/36 facilities** walk from a clear spawn to extraction with a real CharacterController (pump_annex 11/12, research_wing 12/12, deep_plant 11/12; objectives 86/88). Old ramp: 5/36. Fixes that got here: walk probe lift, player-prefab controller values, slope-vs-ledge links, pg-0.2.0 short-wall stair doors, stacked room heights clamped below the slab above, symmetric links.
- Remaining 2 failures (both seed index 9): diagnosed as a test false negative. The 0.5 m sampling grid sits 0.30 m from boxes beside 1 m equipment aisles. A 0.25 m grid (`af80329`, [run 50227435333](https://github.com/whkoerner/Containment-Shift/actions/runs/50227435333)) REGRESSED to 26/36 (stair transitions failed), so the grid is back to 0.5 m. Better fix for next session: probe at aisle centres or with the player radius (0.3) instead of 0.35, then rerun. PR #16 merge conflict with its base resolved at `a3616dd` (kept the IL2CPP job, now checking the pg-0.2.0 hash file).
- Also still open: up to 13 non-objective rooms per archetype unreached (see `unreached=` and `blockers=` in results.txt).
- Next session: start from the continuation prompt below.

### Continuation prompt
1. Read the vault first (this branch, PR #10, plus Sol's PR #15): 00_Index, CurrentStatus, Architecture, Decisions, ProcGen, ProcGenProfile, then Handoffs/2026-12-17-claude-grab-procgen-net and Sol's cooling handoff. Verify live heads of PRs #6, #9, #11-#16 and anything newer; trust the latest Actions evidence over notes.
2. If the laptop's Unity Hub is signed in and computer use is approved: T04 in `_cs-validation\baseline-pr6`, then door (PR #9) and grab (PR #12) with two windowed players using aim + E/F; separate host/client logs and exact SHAs. Otherwise state the blocker once and continue. Never call Linux results Windows results.
3. Finish PR #16: read the latest walk artifact, fix the causes of any blocked doorways or unreached rooms, and bump the generator version for any output change. Reconcile pg-0.2.0 with PR #14's pinned pg-0.1.0 hashes before either lands (D-015).
4. Integrate host-owned doors and grabbables into a facility joined through PR #13, in an isolated scene; coordinate any ticket field with Sol (D-012). Leave the coolant simulation to Sol.
5. Rules: claude/ branches, draft PRs, never merge, don't edit Sol's shared files, no credentials in the vault, never mark unexecuted tests passed.
6. Before finishing, re-read and update this vault with SHAs, run links and PASS / FAIL / NOT RUN results.

## Sol · P01-M04 · Profile milestone

Profile contract published on `sol/procgen-profile-cooling` at `6fd98ef5a9ca916679ff9d69b8028456102bbd4f`, stacked on PR #11 at `60919d7`. Plain .NET 8 Release on Linux: 24 passed, including the 104 exact ratings and the 3,000 existing generator hashes. Unity on this SHA is pending. Cooling model and mission validator are the next work on the Sol branch. Claude owns Unity interactions and PR #13 manifest sync.

## Sol · P01-M04-T01–T03 · Coolant bench verified on Linux

- Draft [code PR #14](https://github.com/whkoerner/Containment-Shift/pull/14), tested commit `94258b0c0bc0d0cb5fcb3367c98df6022aa30a52` on `sol/procgen-profile-cooling`. Draft [vault PR #15](https://github.com/whkoerner/Containment-Shift/pull/15) follows the authoritative PR #10 vault.
- Plain .NET 8.0.419 Release, Linux, NUnit 3.14: 32/32 passed. Existing 3,000 CSPG hashes matched. Two replaying simulations ran 1,000,000 ticks each and conserved modeled liquid and heat. One thousand pump_annex seeds yielded 764 bindable missions with a verified solo route, including 405 with both routes. The other 236 explicitly lacked eligible equipment. Core built as netstandard2.1 with zero warnings.
- [Unity 6000.6.7f1 run 50222692757](https://github.com/whkoerner/Containment-Shift/actions/runs/50222692757) **passed** at `2d67da496a77c850098f536ae76aa1855144f930`. EditMode 32/32, isolated Linux player build succeeded, and the player exited 0 after the breaker, trip, bypass, repair and extraction checks. [Unity evidence artifact](https://github.com/whkoerner/Containment-Shift/actions/runs/50222692757/artifacts/17194920092). Physical traversal and controls, multiplayer state and late join, Windows and campaign save integration await acceptance.
- The separate-assembly .NET suite also passed 32/32 at `b83af97342e62a27e0abe937b559803a54403906`. A read-only source overlay with PR #13 `20379c6` passed 41/41 .NET tests. This check covers the combined engine-free sources. [Shared Claude handoff](https://github.com/whkoerner/Containment-Shift/pull/13#issuecomment-7829652508). See [[Handoffs/2026-12-17-sol-cooling-recovery]].
- Live upstream: PR #11 advanced to `942adae` with IL2CPP hash-runner and workflow changes outside the cooling files. PR #13's [join run 50219579613](https://github.com/whkoerner/Containment-Shift/actions/runs/50219579613) passed on `20379c6`. It validates the existing manifest handshake. The cooling overlay needs its own integration evidence.

## December 18 · Astra field checkpoint

See [[Handoffs/Astra-Field]] for drafts #20 and #21, 35 passing .NET tests, the open Unity traversal failure and the #19 interrupted-QA reproduction. Claude retains asset production.

## December 18 · Sol procedural generation and infrastructure QA

P01-M04-T03 follow-on. Source candidate [`a7e5e75`](https://github.com/whkoerner/Containment-Shift/commit/a7e5e75a1edb7c878916e1b1b605de066f8fdeb9), based on Sol's generated sockets at `e003c8c`. Plain .NET 8 Release passed 35/35. Across 30,000 layouts all baseline manifests matched and all 16,767 coolant-capable facilities had a service path. Of those, 1,397 had an alternate avoiding the primary room crossings. Research Wing had no eligible coolant mission in 10,000 samples. See [[Handoffs/Sol-Service-Routing]] for reproducible cases, ownership, and the next Unity/asset gate.

## December 18 · Sol Excavation and destructible facility prototype

[Draft #29](https://github.com/whkoerner/Containment-Shift/pull/29) at `bba08a81cbaad4185698989a725283d6ff701722`. Opt-in three-level Excavation, authored gantry and plenum occupancy, panel shortcut and repairable ventilation demonstrator, and Research Wing data-recovery eligibility. 40/40 engine-free tests, 46/46 in Astra's isolated source overlay, 30,000 existing sweep entries unchanged, and 1,000/1,000 valid Excavation layouts. Pinned Unity 6000.6.7f1 compiled the candidate and passed 40/40 EditMode tests on Linux. [Unity run](https://github.com/whkoerner/Containment-Shift/actions/runs/50461102103). The next gate is a host-owned Unity panel/capsule test against seed 1. See [[Handoffs/Sol-WorldGen-Destruction]] and [[Decisions]] for scope, $0 policy, evidence, and owning agent handoff.


## December 19 · SOL gameplay backbone checkpoint

[Draft #31](https://github.com/whkoerner/Containment-Shift/pull/31) extends Astra’s first-person Pump Annex #24 from `727456dc066127ce76f745612f182e40f8cec5e2`. The candidate adds an entry-lock preparation phase, a six-minute active window, failure and extraction summaries, a shared Flux bank, a cooperative three-shift quota and an in-place reset. See [[Handoffs/Sol-Gameplay-Backbone]] for tests, known limits and assignments.

## December 19 · New career/endgame design direction
Owner approved adding [[CareerCasinoRoguelike]] now. Recorded on a docs-only branch from PR #32 at `dc629a7d9ce568b6d1433087d5d1eb6bf4001e94`; D-017, P06-M02-T01–T05. Status: design recorded, gameplay work unassigned and not started. Next action: claim the small career/ledger and casino transaction prototype against the live #31 lifecycle, coordinate ownership, and keep current field/Studio assignments intact. No tests or builds claimed for this documentation change.
