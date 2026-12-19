---
title: Current Status
project: Containment Shift
updated: 2026-12-17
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

## Sol · P01-M04 · Profile milestone

Profile contract published on `sol/procgen-profile-cooling` at `6fd98ef5a9ca916679ff9d69b8028456102bbd4f`, stacked on PR #11 at `60919d7`. Plain .NET 8 Release on Linux: 24 passed, including the 104 exact ratings and the 3,000 existing generator hashes. Unity on this SHA is pending. Cooling model and mission validator are the next work on the Sol branch. Claude owns Unity interactions and PR #13 manifest sync.

## Sol · P01-M04-T01–T03 · Coolant bench verified on Linux

- Draft [code PR #14](https://github.com/whkoerner/Containment-Shift/pull/14), tested commit `94258b0c0bc0d0cb5fcb3367c98df6022aa30a52` on `sol/procgen-profile-cooling`. Draft [vault PR #15](https://github.com/whkoerner/Containment-Shift/pull/15) follows the authoritative PR #10 vault.
- Plain .NET 8.0.419 Release, Linux, NUnit 3.14: 32/32 passed. Existing 3,000 CSPG hashes matched. Two replaying simulations ran 1,000,000 ticks each and conserved modeled liquid and heat. One thousand pump_annex seeds yielded 764 bindable missions with a verified solo route, including 405 with both routes. The other 236 explicitly lacked eligible equipment. Core built as netstandard2.1 with zero warnings.
- [Unity 6000.6.7f1 run 50222692757](https://github.com/whkoerner/Containment-Shift/actions/runs/50222692757) **passed** at `2d67da496a77c850098f536ae76aa1855144f930`. EditMode 32/32, isolated Linux player build succeeded, and the player exited 0 after the breaker, trip, bypass, repair and extraction checks. [Unity evidence artifact](https://github.com/whkoerner/Containment-Shift/actions/runs/50222692757/artifacts/17194920092). Physical traversal and controls, multiplayer state and late join, Windows and campaign save integration await acceptance.
- The separate-assembly .NET suite also passed 32/32 at `b83af97342e62a27e0abe937b559803a54403906`. A read-only source overlay with PR #13 `20379c6` passed 41/41 .NET tests. This check covers the combined engine-free sources. [Shared Claude handoff](https://github.com/whkoerner/Containment-Shift/pull/13#issuecomment-7829652508). See [[Handoffs/2026-12-17-sol-cooling-recovery]].
- Live upstream: PR #11 advanced to `942adae` with IL2CPP hash-runner and workflow changes outside the cooling files. PR #13's [join run 50219579613](https://github.com/whkoerner/Containment-Shift/actions/runs/50219579613) passed on `20379c6`. It validates the existing manifest handshake. The cooling overlay needs its own integration evidence.

## Claude update, 2026-12-18 03:15 PT: ComfyUI visual AI engine for Workforce 2.0 (PR #19)
Outcome: ComfyUI 0.49.0 installed in isolation on the laptop and generated a real image-to-3D mesh (TRELLIS.2, 60 s, ~11.3 GB peak device VRAM); Blender refinement (sandbox) produced a watertight 30k-tri model. Worker and Studio integration written and passing sandbox tests; not yet run through the worker on hardware. Revision: 30be23f on `claude/local-workforce-v2`. Evidence: hardware run record and previews in `tools/workforce2/evidence/comfyui-bellows-v2`; details, licences and limits in [[Workforce]]. Next action: record the Bellows concept revision, then one worker-driven ComfyUI task on the laptop.

## Claude update, 2026-12-18 10:10 PT: Asset Studio 23/23 on the laptop; Bellows root cause fixed
Outcome: Studio acceptance 23/23 PASS on hardware after fixing the Start pipe hang. The first Bellows went wrong because the whole sheet (9 drawings) was reconstructed; reference isolation, yaw/rotation fixes, adaptive 12-attempt Quality production, attempt preservation and an All outputs tab are deployed. Revision ae41e89 on `claude/local-workforce-v2` (PR #19). Evidence: tools/workforce2/evidence/studio-acceptance-windows-20261218, evidence/bellows-cs0002-recovery. Next action: owner unlocks the laptop; Claude starts the queued CS-0002 repair + Quality run (tasks 8, 7). Details in [[Workforce]].

## Claude update, 2026-12-18 10:50 PT: Bellows recovered and regenerated on the laptop
Outcome: the original candidate was repaired on hardware (1 body instead of 9). A new Quality run produced single-creature candidates (judge 5/5, 15 % and 23 % size) in 10 minutes. Sleep/termination recovery now works on hardware, with no-sleep and hung-generation fixes added. Revision 44e4ec3 (PR #19). Evidence: tools/workforce2/evidence/bellows-cs0002-recovery. Next action: owner reviews CS-0002 in Asset Studio → All outputs. Then: Blender inspection of the new library assets, a triangle budget from the concept sheet, a sustained multi-concept unattended run, then the 8-hour overnight run with approved or disposable concepts only.


## Claude update, 2026-12-18 12:15 PT (Workforce Phase 2: quality, rigging, animation, app reliability)

Branch `claude/local-workforce-v2` (PR #19, draft). Commits: `c04a1f2` mesh QA + pipeline v2, `f73b4d1` Studio responsiveness/progress/cancel, `becc60c` rig library + pipeline + clips (synthetic humanoid), `97fc25f` CS-R0001 kit, `867165c` Marionette stand-in + rig fixes. Evidence is labelled by type under `tools/workforce2/evidence/phase2-*`.

- **Sandbox only (Blender 5.3.1 headless, no GPU, no Unity, no Windows hardware run):** CS-0002 defect diagnosis (raw meshes clean; LOD faceting came from decimation/UV/normal handling), refine pipeline v2 on a03 only, rigging pipeline, procedural Marionette stand-ins A/B/C (17/20, 17/20, 18/20 deformation tests; 6/8 clips; walk and run fail foot slide/penetration limits), CS-R0001 modular kit (24 pieces, 5 variants, all measured kit and clearance checks pass), Studio browser tests (7 pass).
- **NOT done / unverified:** Marionette generation (no concept image; no text-to-image model installed; stand-ins are not production art), UVs/PBR textures for Marionette, quadruped template, LOD skeleton transfer on real meshes, Unity import of anything, live ProcGen manifest fit, navmesh, hardware run of v2 pipeline and new Studio, mesh repair/retopology module, automated QA store in the worker, teeth/claw/finger feature preservation.
- **Next action:** owner supplies or approves a Marionette concept image (or a local text-to-image model install); then deploy this branch to the laptop and run the smoke test; then Unity isolated-scene import of the lab kit and rigged creature on the pinned editor.
- Rules kept: no Astra branch touched, nothing imported into the active Unity project, no spending.

## Claude update, 2026-12-18 13:00 PT (Workforce performance/scalable graphics assignment)
- Outcome: Marionette A seed 1 (owner-chosen from SDXL concepts; C seed 1 kept as alternative) generated locally with TRELLIS (hardware, laptop, ~55 s each), then optimized, rigged and tested in the SANDBOX (bpy 5.3.1; not hardware, not Unity).
- Concepts: SDXL base 1.0 installed on the laptop (sha256 verified, isolated ComfyUI). Raw sources preserved under laptop `reports/marionette-trellis/cand_{A,C}_s0` and `reports/concept-gen/CS-0003`. Optimized/rigged package under laptop `production-marionette/marionette_A` (outside Unity; not imported; `mpkg.part0*` are leftover transfer parts, safe to delete).
- Optimization (sandbox): `profiles/optimization_profiles.json` + `opt_profiles.py` (CS-0003 override 25k/12k/5k/1.5k). refine v3 adds non-manifold repair on source (1 edge repaired; decimated LODs still show 1 non-manifold edge) and baked AO + packed ORM (AO measured from source; roughness HEURISTIC; metallic 0 assumed; no emission data). LOD0-2 visually hold; LOD3 at 1,500 FAILS visually, 2,500 proposed (needs owner decision). Height 2.56 m vs 2.5 target.
- Rig (sandbox): auto-rig worked first run without overrides (53 bones, max 4 influences, LOD1-3 same skeleton, rest matrices equal). Deformation 12/20 (fail: shoulders, hips, finger curl), clips 2/8 (idle, jaw_open pass; walk slide 7.65 cm vs 3 cm, run, turn, attack, react, death fail). blend_scale 0.4/0.7 did not help. NOT acceptable for gameplay.
- App: `/api/optimization_reports` + "Optimization reports" card (Studio UI browser tests 7/7 pass); `opt_report.py` builds the report. Lab kit: `room_budget.py` (static count analysis only; 24/24 pieces within budget, instancing draw-call numbers are estimates).
- NOT done: Unity benchmarks (Unity project not reachable from the laptop VM; no editor verified), quad retopology, anatomy-aware retopology, digitigrade legs, crouch/crawl/pursuit clips, feature-preserving teeth/claw handling, hardware run of v3 pipeline and Studio UI, silhouette/surface-deviation gates, quality-gate auto-retry, texture compression, lab kit LOD/atlas work.
- Decisions needing owner: LOD3 budget exception (2,500), whether to continue with A or switch to C, 2.5 m scale.
- Next: improve shoulder/hip skin weights (or dual-weight regions), fix walk IK, add remaining clips, add quality-gate retry, Unity isolated-scene import once the project path is available.

## Claude update, 2026-12-18 13:50 PT (Stage 4: installed-application testing and staged engine)
Evidence classes are kept separate. **LOCAL = ran on the Windows laptop through the installed application. SANDBOX = cloud container. COMPONENT = unit test with faked stage tools.**
- LOCAL: `app/healthcheck.py` (launcher 32) ran real probes on the laptop: 12 PASS incl. Blender 5.3.1 headless + numpy, workforce Ollama 0.40.24 + model, RTX 5070 Ti, all 5 TRELLIS workflow model files, SDXL checkpoint size, config keys, and ComfyUI actually started and reporting a CUDA device. It also caught (honestly) that the running Studio was an older build than the installed files; restart fixed it. Evidence: `tools/workforce2/evidence/stage4-installed-studio/`.
- LOCAL: automated UI check without any click: `app/uishot.py` (launcher 33) uses Edge's own headless screenshot against the running Studio; Monitor/System panel verified rendering (running commit matches installed commit, Ollama connected, GPU/VRAM/RAM/disk, rigging enabled, SDXL installed). Working flags: `--headless=new --timeout=20000` plus `/api/shotwait` load hold (`--virtual-time-budget` hangs here).
- LOCAL: Studio exposes `POST /api/jobs/submit_brief` and `GET /api/pipeline_jobs`; the Production tab has a "New job from a written brief" card. The supported automation client `app/studio_client.py` (token from `reports/.studio-token`, written at each Studio launch) submits and polls over the same HTTP API.
- **Test A (fresh Marionette through the installed Studio API, run 1, commit 53652c0): LOCAL, unattended, completed in ~5.5 min**: brief 0 s -> concept 64 s -> TRELLIS 104 s -> refine 85 s (LOD 25,000/12,000/5,000/1,500; 0 non-manifold on LOD0) -> rig 72 s -> gate. Verdict: **NOT gameplay-ready** (deformation 7/20; clips walk/run/turn/attack/react/death/jaw_open failed). Evidence: `evidence/stage4-test-A-fresh-marionette/`. The generated concept was a skull-faced skeleton (the brief asked for a smooth featureless face) because the engine took the first candidate with no judge; the 3D result faithfully reproduced that. This is a real engine gap, not a pass.
- Engine fix (COMPONENT tests 5/5 + Test A re-run in progress): vision-judged concept selection (3 candidates, hard-reject skeleton/exposed bones unless the brief asks, stronger-negative retry); tool invocations for rig are now logged.
- Engine v1 (`app/pipeline.py`): brief -> automatic workflow/category/rig-template/budget; persistent `job.json`; stage graph brief, concept, generate3d, refine, rig, gate (characters/props) and room_kit, room_assemble, room_qa, gate (environments); checkpoint resume; strategy-based retries (refine surface-smooth, concept negative prompt); critical failures block `gameplay_ready`. Known limits: rig stage has no failure-specific repair yet; no GPU lock against the production worker; prop path has no retopology/rigging; texture materials are baked vertex-colour only; Unity never tested.
- Operator note: Explorer double-click targets shift when the list scrolls; one accidental launch of launcher 30 re-ran TRELLIS on the same two candidates with the same seeds (harmless, finished cleanly, GPU released).


## Claude update, 2026-12-18 15:45 PT: Priority 0 (Unity access, playable build, Asset Testing Playground)
**The Unity blocker is resolved.** Unity 6000.6.7f1 is installed and runs headless on the laptop. Studio launchers 35 (game build), 36/39 (playground rebuild + unattended validation) and 37 (workspace) drive it; the Studio server has a new "6 Game & Unity" tab and `/api/unity*` endpoints.
- Authoritative Unity project: this repo; isolated build clones live in `Desktop\Containment Shift\_unity\projects\` (seeded from the existing `_cs-validation\baseline-pr6`; the older `Documents\ContainmentShift-Unity` project is the Oct-30 prototype and is untouched).
- **Playable baseline = PR #6 `fix/annex-session-controls` @ 2dd4eac** (Annex greybox, session controls). Door (#9), grab (#12), procgen (#11/#13/#16/#17) are separate branches and NOT in the build. Windows development build produced LOCALLY (exit 0); not play-tested by Claude.
- **Asset Testing Playground** (Studio-owned overlay `tools/workforce2/unity_playground`, copied only into the isolated clone): 5 areas, first-person controls, flashlight, spawn/remove/clear, clip selection, LOD cycling, lighting presets, measured HUD, red validation-failure banner. Built LOCALLY; ran unattended on the RTX 5070 Ti: Marionette run 3 (25k/12k/5k/1.5k) and CS-0002 Bellows (50k/25k/10k), 8 clips played, avg 4.7-6.8 ms (measured, dev build). The Marionette react clip visibly stretches the neck in Unity (known defect, now seen in the engine).
- Desktop workspace `Desktop\Containment Shift` with shortcuts 01-09, all verified (see evidence/priority0-unity-playground/workspace-verify.json).
- Studio-to-Unity: `app/unity_bridge.py` stages assets as files + import.json; Unity editor script imports (Generic rig, base/normal/AO material; ORM not mapped, reported), builds scene and player. Evidence class: LOCAL, installed laptop, not human-validated.
- **Not done:** prefab/LODGroup/collider generation, delivery packages, asset library records and 3D browser viewer, one-click approve/lifecycle states in Studio, Unity benchmarks (path now exists), lab in playground, Grinning Widow. Marionette rig still fails validation (arm bones own no skin vertices); Test A run 4 ended in bounded failure.


## Claude update, 2026-12-18 17:00 PT: playtest feedback round (playground pg-2026-12-18.6)
- **Automated build management (LOCAL, verified):** Studio's Game & Unity tab now starts playground/game builds, polls progress, shows compiler errors and the last-good build is kept by `Unity-Build.ps1`. Root cause of "rebuild does nothing" was the spawned PowerShell dying on invalid inherited handles; fixed with `spawn_logged()`. Studio can restart itself (`/api/studio/restart`).
- **Playground changes:** colliders on creatures, modular lab area 6 (CS-R0001 operational/breach FBX), global/auto/manual/per-instance LOD, screen-size LOD, no shadows on LOD2+, build banner, measured CPU/GPU/draw-call HUD, on-screen control panel (Q), graphics presets Low..Ultra, benchmark mode (`-cs-bench`, Studio button).
- **Benchmark (LOCAL, unattended, dev build, 1280x720, RTX 5070 Ti):** GPU-bound; animation, collision and offscreen-animation cost negligible. 800 creatures auto LOD: 44.2 ms (v4) -> 28.9 ms (v5); shadows off 12.9 ms. Evidence `tools/workforce2/evidence/bench-local-20261218*`.
- **Sandbox only:** rig_lib arm-hugging-torso fix (Marionette deformation 9->15/20); not yet validated via Studio/laptop/Unity.
- **Not done:** collision/physics validation tests, lab dimension check vs procgen contracts (Unity bounds 14.6x11.6 m vs nominal 12x9, unverified), black-slab diagnosis, Report Problem feature, prefab/package automation, mouth/jaw rig, attack/death/eating clips, human verification of the panel.


## Claude update, 2026-12-18 17:35 PT: Asset lifecycle and storage management (Studio)
- **Fixed (LOCAL, verified through the installed Studio on the laptop):** TXT-only requirements interpretation now works (text model when there is no image; text+image and image-only still work; empty concepts get a clear message). Measured: text-only read 16.4 s, qwen3.5:9b, produced name/category/dimensions/features. Category is detected FIRST (8 classes); unsupported types (linked/transforming) are explained and refused instead of defaulting to a parametric generator. `POST /api/jobs/from_concept` builds the job from the detected class and the concept's rigging settings (rigging on/off + skeleton type configure the engine; articulation options are recorded but today's rig builder does not build separate jaw/tongue/finger/eyelid controls).
- **Notifications:** a background job now shows "Request received, processing" and only reports Succeeded/Completed with warnings/Failed/Cancelled when it really finishes (the old "Done" appeared as soon as the request was accepted).
- **Lifecycle/deletion/retention/storage (`app/assetmgmt.py`):** states, archive/restore/reject/favorite/protect, preview-then-confirm trash with file/size/blocker listing, restore, Empty Trash (typed phrase), retention policies (defaults per the assignment; permanent deletion OFF unless enabled; scheduled cleanup opt-in), dependency protection (active jobs, staged/approved game assets, Unity scenes/prefabs/materials, job records, protected flag), knowledge records kept after deletion, storage dashboard (categories, sort, reclaimable, low-disk warn/block that pauses new jobs). Concept list has search and filters.
- **Evidence:** sandbox component tests `tests/test_assetmgmt.py` (7) and `tests/test_studio_assetmgmt.py` (5), both pass. LOCAL acceptance on disposable ACC-* concepts: text-only/mixed/empty interpretation, unsupported refusal, favorite/archive/protect, trash preview (4 items, 1 protected blocked) then confirm (3 moved), restore, wrong-phrase empty-trash rejected, correct phrase deleted only the 2 disposable test items; real CS-0002 Bellows trash preview BLOCKED by 5 dependencies (staged game asset, Unity scene/content/material, job record); low-disk guard refused a new job. No existing user asset was deleted.
- **Not done / next:** scheduled-cleanup and retention execution not run on the laptop (previewed only, to avoid touching existing practice assets); rig builder does not yet consume fingers/jaw/tongue/eyelid options; no UI test of the bulk confirmation dialogs (API exercised); ACC-TXT-001 and protected ACC-EMPTY-001 remain as disposable test items.

## Claude update, 2026-12-18 17:45 PT: Advanced Character Production sprint, first slice (revision 07d5808 + vault commit)
- **Dimension axis fix (LOCAL, installed Studio, restarted via its button):** `app/dimparse.py` parses written dimensions deterministically (m/cm/mm/ft/in; wide/long/deep/tall/high/height; labelled triples; unlabelled triples are NOT guessed) and overrides the model, flags swapped axes and out-of-range values, and marks model-only values unverified. Live retest on disposable ACC-TXT-001 ("1.1 m tall and 1.8 m long"): z=1.1 (height), y=1.8 (length), model-only width left empty; earlier run had them swapped. Sandbox tests 5/5.
- **Retention (SANDBOX component test, disposable workspace):** aged practice concepts are moved to recoverable trash by `run_cleanup`; protected, active-task and game-asset concepts and fresh/real concepts survive; restore returns files intact; permanent delete stays off. NOT run on the laptop's real workspace. Confirmation dialogs were not clicked through in a browser (API only).
- **Anatomy-aware rig planner (IMPLEMENTED, PLANNED ONLY):** `app/rigmodules.py` assembles modules (core, neck/head, humanoid arms+fingers+legs, quadruped limbs, eyes+eyelids, jaw+tongue, expandable snake-like jaw with segments/quadrate/throat for Grinning-Widow-style text, tail, ears) with bone roles control/deform/ik_target/runtime and facial blend-shape list; creatures are not forced into a humanoid skeleton. Shown as `planned_modules` in the concept's rig status. Live on the laptop for ACC-TXT-001: quadruped, 30 deform + 4 IK + 1 control bone. Sandbox tests 4/4. **Not generated in Blender, not weighted, not deformation- or Unity-validated.**
- **Known gap found:** the planner reads articulation from the saved rigging spec, so text such as "hinged jaw" only produces a jaw module after the owner applies the reading (or the planner should also consult extraction.json); not fixed yet.
- **Not started this slice:** rig-friendly generation/geometry prep, body deformation work (Marionette 15/20 is sandbox-only), facial/jaw geometry and blend shapes in Blender, animation quality, failure-specific repair, materials, adaptive time budgets, candidate selection, prefab/Test-in-Playground delivery, fresh Marionette/Grinning Widow acceptance jobs.
- **Next:** wire the planner into the Blender rig stage (jaw/eye/eyelid/finger bones + weights), then validate on the Marionette through Studio.

## Claude update, 2026-12-18 17:35 PT: response to Astra's review of 0f47317 (PR #19 comment)
- **Reproduced from code, then fixed (SANDBOX component tests with disposable fixtures; not Windows production):**
  1. A stage left `running` at MAX_TRIES (crash during the final attempt) was skipped and the gate accepted it. Now such a stage is marked failed on resume ("interrupted during final attempt"), the job stops, and the gate refuses to run while any required stage is not done/skipped.
  2. The gate now lists incomplete stages and stages marked done without recorded evidence (outputs) as blockers; on resume a done stage without evidence is re-run.
  3. Technical QA is separated from owner approval: verdict has `technical_qa_passed` and `owner_approval` ("not given"); `gameplay_ready` remains only as a legacy alias of technical QA. Studio label now reads "Technical QA passed (owner approval is separate)".
  4. Job ids carry a random suffix (25 submits in one second give 25 unique ids).
  5. Single admission/lease boundary in `wfdb`: `claim()` / `claim_next()` are atomic (BEGIN IMMEDIATE) and record a lease owner; `recover()` never requeues a task leased by another live connection (worker passes a pid-liveness check, otherwise a 15-minute lease TTL); the worker uses `claim_next()`. Two threaded connections claimed 60 tasks with no duplicates.
- Tests: `tests/test_astra_review.py` (5), pipeline engine 8 and worker sandbox pass, asset/studio/dimension/rig tests pass. Not run: the Windows worker against a real production queue.
- Not changed: Astra's #20 harness and Astra-owned files. "Another department" admission design is only this lease boundary so far.

## Claude update, 2026-12-18 17:35 PT: facial rig modules in the Blender rig stage (first slice, opt-in)
- **Implemented:** `rig_lib.face_bones` adds eye, eyelid (upper/lower), tongue chain, expandable-jaw segments and throat bones to a built skeleton when the rig request has a `face` spec; `rig.py` adds facial deformation tests (eye look, eyelid close, tongue curl, jaw gape, throat swell) and records `face_bones.accepted/failed_tests/status`. Positions are ESTIMATED from head proportions (no eye/teeth landmark detection yet).
- **Measured (SANDBOX, synthetic humanoid fixture, Blender via bpy; not the Marionette, not laptop, not Unity):** 14 face bones added (67 bones total). Eye look and eyelid close passed; throat swell passed; **jaw_open_25 REGRESSED** (baseline without face bones passes with 0 new self-intersections; with estimated face bones: stretch p99.9 2.11, 442 new self-intersections), **tongue curl and jaw gape failed** (stretch up to 2.58, 553 new self-intersections). Baseline remains 8 failed tests (shoulders, hips, fingers), unchanged by the face work.
- **Conclusion:** the facial rig is NOT working; estimated bone placement on a head without real eye/mouth geometry damages the existing jaw. Now reported as "NOT ACCEPTED" automatically. Face bones stay opt-in and are NOT wired into production jobs.
- **Next:** landmark detection of eyes/mouth from geometry, real internal mouth geometry, per-region weights (not nearest-bone labels) for face bones, then rerun on the Marionette through Studio.
- **17:36 follow-up (SANDBOX, synthetic fixture):** estimated facial bones now may only claim vertices within 3% of body height of themselves. Full face set: tongue curl and throat swell pass, eye look and eyelid close pass, but jaw_open_25 (1.89 stretch, 442 new self-intersections) and jaw_gape_60 (2.31, 460) still fail. Isolation run with eyes and eyelids only: eye/eyelid tests pass, jaw_open_25 still fails on edge stretch (1.99 vs baseline 1.66, limit 1.8) with 0 new intersections, so even the eye bones disturb the jaw weights (the weight diffusion/jaw-label step), and the tongue/jaw-segment/throat bones add the self-intersections. Facial rig remains NOT ACCEPTED; next fix is to weight face bones in a separate pass after the body/jaw weights are fixed, so they cannot change them.

## Claude update, 2026-12-18 17:42 PT: facial-module isolation matrix (SANDBOX, synthetic humanoid fixture; `tests/face_isolation.py`)
Same mesh, one rig run per configuration (jaw_open_25 stretch limit 1.8, new self-intersections limit 400; baseline body rig = 1.66 stretch, 0 intersections, PASS):
| config | bones | jaw_open_25 | own face test |
|---|---|---|---|
| eyes only | 55 | FAIL, stretch 1.97 (0 intersections) | eye look pass |
| eyelids only | 57 | FAIL, stretch 1.99 (0 intersections) | eyelid close pass |
| throat only | 54 | FAIL, 455 new self-intersections (stretch 1.67) | throat swell pass |
| tongue only | 57 | PASS (1.66, 0) | tongue curl FAIL |
| jaw segments only | 56 | PASS (1.66, 1) | jaw gape FAIL |
| complete face | 67 | FAIL (1.89, 442) | jaw gape FAIL |
- **Attribution:** eye and eyelid bones regress the jaw through edge stretch (they take head vertices the jaw weights depend on); the throat bone regresses it through intersections; tongue and jaw-segment bones do not disturb jaw_open but fail their own tests. A separate-pass weighting experiment (face weights only on vertices they clearly own) made jaw_open worse (2.35) and was reverted; the nearest-bone claim radius limit (kept) did not fix it. No change to the 8 existing body failures.
- **Decision:** all facial modules stay experimental and disabled for production. Next: region masks (eye/lid regions detected from geometry, bounded to small patches) instead of global nearest-bone weighting, then re-run this matrix on a mesh with real eye/mouth geometry.
- **Received 17:35:** new assignment "Autonomous Character Production, Reliability and Advanced Asset Engineering". Priority 0 status: fail-closed gate, unique ids, atomic claims and leases are in (sandbox); still open: heartbeats/expiry thread, required-output-file and matching-revision checks, running Astra's supplied probes. 

## Claude update, 2026-12-18 17:58 PT: experimental build option for Astra's field-shift branch (requested in Astra's PR #19 handoff comment; owner approved adding it)
- **Implemented and integrated into Studio (Game tab, under Play Latest Game):** "Build experimental" and "Play experimental (checks full SHA)". Build runs `Unity-Build.ps1 -Name field-<timestamp>-<id> -Branch astra/field-shift -Method FieldShiftBuild.Windows -Kind experimental -Inner`, no `-Playground`, in Studio's own isolated clone (read-only fetch of the branch; Astra's worktrees/branches untouched). Needs a confirm dialog; refused while the production worker is running (production keeps priority) unless explicitly overridden. Play refuses unless: folder name is plain, build.json is kind experimental on that branch, the recorded commit is a full 40-char SHA matching the folder name, the build's status file says built with the same SHA, an optional expected SHA matches, and the exe exists. Stable "Play latest game" is unchanged and remains the default.
- **Evidence:** component tests `tests/test_expbuild.py` (8) pass in the sandbox. LOCAL (installed Studio, restarted): the new row renders, the experimental list is empty, build without confirm is refused, unknown and path-traversal folder names are refused. **No experimental build has been run and nothing was launched**; the Unity build, the SHA-gated launch and the build script's `-Method` handling for `FieldShiftBuild.Windows` are NOT validated.
- **Not done (needs Astra/owner):** keeping the generated station collider/pivot/access cell/network root when swapping visuals is Astra's Unity-side concern; #25's .NET replay needs an operator-approved idle slot, not scheduled; no scheduled job was added.

## 2026-12-18 ~19:00 — Body deformation experiments (SANDBOX, synthetic humanoid fixture only; not Marionette/laptop/Unity)
Baseline body rig: 8 failing tests (shoulder_raise/forward L+R, hip_flex L+R, fingers_curl L+R). Tried two evidence-driven weight options, both default OFF (maturity 1-2, no production effect):
- `region_restrict` (limit influences to skeleton-tree neighbours of the vertex's home bone), radius 1 and 2: WORSE. r1 → fingers 3.2/3.3k intersections, more failures (tests 18/19 fail); r2 → shoulder_raise 3.17-3.26, fingers 2.3k intersections. Rejected.
- `crotch_split` (pelvis vertices below hip joints reassigned to the thigh on their own side): hip_flex_80_L 2.099 → 2.082, 68 intersections, still FAIL. Negligible.
Diagnosis stands: failures are in chest/clavicle/armpit topology, crotch edges with tiny rest length, and adjacent finger geometry (fingers nearly fused). Weight assignment alone is unlikely to fix these; next candidates: corrective shape keys / pose-space correction, finger separation by hand-axis segmentation, shoulder joint placement/clavicle roll. Thresholds NOT changed. Eye/eyelid bounded masks not started.

## 2026-12-18 ~19:25 — Validation methodology + rigging-provider research (SANDBOX / web research only)
**Measurement check (SANDBOX, synthetic fixture 588k edges, median edge 3.5 mm):** near-zero rest edges (<0.05% of height = 0.86 mm) are 262 edges (0.045%); no edge ≤1 µm. Excluding them leaves p99.9 stretch essentially unchanged (shoulder_raise_L 2.917→2.914; hip_flex_L 2.099→2.097; fingers_curl_L 1.844→1.825, the only one that would drop near the threshold, still fails at 1.825>1.8). Overstretched edges that are near-zero: 0.1–2.4%. Conclusion: near-zero edges are NOT the cause of the failures (earlier "135x" crotch ratios were real but few); failures are genuine deformation, not measurement artifacts. Absolute edge delta p99.9 is 2.4–5.7 mm — small in metres because the fixture mesh is very dense; this explains why the relative metric is strict but is NOT a reason to loosen it. Thresholds unchanged. rig.py now records `rest_edge_stats` and per-test diagnostics (`edge_stretch_p999_excl_near_zero`, `abs_edge_delta_p999_m`, `overstretched_edges`, `overstretched_near_zero_pct`); pass/fail logic unchanged. Fixture also has 98 pre-existing rest self-intersections (source-geometry defect, already subtracted from "new" counts).
**Provider research (web, nothing installed):** UniRig (VAST-AI-Research, SIGGRAPH'25): code MIT, HF weights tagged MIT, trained on Articulation-XL2.0 (CC-BY-4.0); skeleton+skinning. SkinTokens (successor, 2026): code MIT, HF weights tagged MIT, GLB in → rigged GLB out, can skin with a supplied skeleton, Qwen3-0.6B backbone (licence of that component to verify); needs NVIDIA GPU ≥14 GB inference per README, CUDA ≥12.1, PyTorch 2.7, flash-attn; Windows support not stated. Our RTX 5070 Ti Laptop has 12 GB → below the stated requirement; may fit with fp16/offload but UNVERIFIED. Third-party ONNX exports exist (QtMeshEditor) but are unvetted. Not benchmarked yet; licences must be re-checked on the actual model cards before integration. Plan: benchmark on identical meshes vs Studio rig as an interchangeable provider, keep current rig as fallback.

## 2026-12-18 ~19:25 — SkinTokens provider: installer built, launch blocked (build/static + LOCAL endpoint check; nothing installed yet)
User authorised SkinTokens/UniRig install (19:13). Findings: device_bash is a 3 GB no-GPU Linux VM, so installs must run natively on Windows through a fixed Studio-launched script. Built `Install-SkinTokens.ps1` (+ `40 - Install SkinTokens provider.cmd`): isolated venv under %LOCALAPPDATA%\ContainmentShiftProviders\skintokens, pinned upstream commit 273b691, Python 3.11, torch 2.7.0+cu128 (Blackwell), requirements, checkpoints via upstream download.py, stack probe (bf16 matmul, SDPA, imports) -> reports\skintokens-status.json. flash-attn has no Windows wheel; upstream hard-requires it only in tokenrig.py and skin_vae_model.py, so `providers/skintokens/sdpa-fallback.patch` falls back to PyTorch SDPA (same maths; patch applies cleanly to the pinned commit — verified in sandbox). Studio gained `POST /api/providers/install` (fixed allow-list, needs confirm:true) and `GET /api/providers/status`; deployed to the laptop and Studio restarted; guards verified LOCAL (unknown provider and missing confirm refused). Launching the install from the browser pane was denied by the auto-mode permission classifier; not worked around. Nothing downloaded or installed. 12 GB vs documented 14 GB VRAM remains UNMEASURED.

## 2026-12-18 ~20:30 — SkinTokens provider: FIRST REAL GPU RESULTS (LOCAL laptop RTX 5070 Ti 12 GB) + provider framework (SANDBOX-validated)
**LOCAL (laptop, user-launched benchmark, results.json):** SkinTokens (pinned 273b691, SDPA fallback instead of flash-attn) ran 8/8 inferences OK on Marionette C raw, Marionette A raw, synthetic humanoid, Marionette A optimized (2 runs each, 4th partial at time of writing). Wall 93-120 s per mesh; torch peak allocated 3.78-3.83 GB, reserved 4.1-4.25 GB, GPU delta 4.3-4.6 GB; GPU max 73 C, ~106-124 W; VRAM returned to baseline after every run. Documented 14 GB requirement is NOT needed for these inputs; 12 GB laptop GPU has ample headroom (BF16 already in use; no offload needed).
**Output (gate 6, SANDBOX validator on LOCAL output):** 1 skin, 28 joints (Marionette) / 52 (synthetic humanoid), weights normalised, max 4 influences, no unweighted joints. Skeleton NOT repeatable run-to-run byte-wise (joint counts equal) — repeatability metric still to be defined (joint-position tolerance). Output drops UVs/materials/textures (use_transfer off), size normalised (uniform scale 0.782 on Marionette A), generic names bone_N, 28 joints with no fingers/face; 75k verts output vs 22k input (re-meshed/split) so it is a rigging oracle, not a drop-in asset: skeleton+weights must be transferred back onto the Studio mesh.
**Deformation comparison (SANDBOX Blender on LOCAL glb; generic skeleton-agnostic test `providers/deform_test.py`, same LIMITS, each bone rotated 60° on two local axes, welded edges; region grouping is crude):** Marionette A optimized — SkinTokens 22 bones/88 poses, 12 fail (torso/hip 9, head/neck 3, arm/hand 0, leg 0), median stretch p99.9 1.30; Studio rig LOD0 39 bones/156 poses, 46 fail (torso/hip 28, arm/hand 18), median 1.45. NOT like-for-like: Studio has fingers/clavicles (more, harder poses), SkinTokens none; poses are unanatomical extremes. Indicative only — SkinTokens limbs look cleaner, both struggle at chest/neck.
**Compatibility record:** working = Python 3.11.18, torch 2.7.0+cu128 (sm_120 ok), diffusers 0.42.1, transformers 5.27.1, lightning 2.6.6, bpy 5.0.1, numpy 1.26.4, scipy 1.17.1 (+requests,tqdm). Failed: diffusers 0.43.0 (LayerNorm removed), attn_implementation flash_attention_2 without flash-attn, helper bound to 0.0.0.0 (now 127.0.0.1), CPU-only torch from default index, hand-edited patch with unclosed paren (caused by regenerating patch without compiling).
**Framework (SANDBOX, unit tests 7 pass; gates 1-2 pass on clean pinned checkout with the 4-file patch; gate 3 GPU proven only by the laptop run above):** providers/{diagnose,registry,gates,validate}.py, provider.json manifest, Install-Provider.ps1, Run-ProviderValidate.ps1, launcher 42. Provider state is derived from passed gates, never from an install. Gate 7 (deformation) = deform_test.py; gate 8 (repeatability) still to define.
