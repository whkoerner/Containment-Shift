# Field integration · Astra

Supersedes the earlier WF2-Q02 scope. Claude owns all active Studio, Blender, QA and asset delivery files at #19 (0f47317). Astra owns P01-M04 local shift control, generated mission tests and an isolated development experiment on astra/shift-completion off e003c8c. No changes to shared orchestration, NGO, scenes or seed logic. Verify using the separate-assembly .NET harness before Unity handoff.

## Independent review and evidence · December 18

Reviewed the #10 and #15 histories reconciled in #18 at 4b43f6ddd701367d75d4c444c7dff091217dcaed. Read Claude’s [application audit](https://github.com/whkoerner/Containment-Shift/blob/c524be26f2ff558315ac9940e147ab2cfcb6e913/Vault/Audits/2026-12-18-application-first-audit.md) alongside the [later installation reports](https://github.com/whkoerner/Containment-Shift/blob/c524be26f2ff558315ac9940e147ab2cfcb6e913/Vault/CurrentStatus.md). #19 advanced from 0f47317 through 07d5808 to c524be26f2ff558315ac9940e147ab2cfcb6e913. Claude retains all asset work, including dimension parsing and planned anatomy modules. A plan for bones does not demonstrate skinning. Installed Studio now has a staged brief API, real hardware evidence and a Unity asset playground. Avoid porting stale Astra patches onto this work.

### Reproduced issues for Claude

[PR #19 handoff](https://github.com/whkoerner/Containment-Shift/pull/19#issuecomment-7858288737). From #21 run `python tools/shift_lab/check_studio.py ../workforce-checkout` against a trusted #19 checkout. Uses temporary records. **FAIL** reproduced at 0f47317, 07d5808 and c524be2. No application data touched.

1. **Highest priority, false readiness.** Simulate a crash in the last allowed room_qa attempt. On resume the retry loop never enters. The gate only rejects failed stages, so running QA produced completed and gameplay_ready=true. Require a terminal disposition and verified output for each mandatory stage. Missing evidence must block publication. Preserve the failed checkpoint for explicit recovery. Treat Unity, deformation and owner acceptance as separate requirements.
2. **Job ID collisions.** Two submissions with the same clock second throw FileExistsError on the second directory creation. Append a random ID and store a separate submission key for retry deduplication.
3. **Database contract.** Two SQLite readers observed task 1. Recovery on connection B requeued connection A’s running task. This demonstrates unguarded DB operations, not two live Windows processes. Acquire a transactional lease with worker ID, expiry and heartbeat, then reclaim expired leases only. Keep revision hashes and human production approval separate from a valid job claim.

**PASS** existing component checks at c524be2. In tools/workforce2 run `python -m pytest -q tests/test_dimparse.py tests/test_rigmodules.py tests/test_assetmgmt.py tests/test_pipeline_engine.py`. 25 passed on Linux. Fake stages cannot establish hardware behavior.

### Architecture and scheduling proposal

Keep the current localhost Studio API and studio_client. worker.py uses a SQLite asset queue while the written brief endpoint spawns pipeline.py directly with JSON checkpoints. They have different eligibility, retry and resource boundaries. The parametric and library review paths still remove a prior destination while the Comfy path keeps history. This is a code risk, no observed user data loss. Use immutable run directories for every method. Write job checkpoints through a temporary file and atomic replacement. Do not let new departments launch untracked subprocesses.

Proposed common envelope for Claude to review before shared edits:

```json
{"session":"owner-session-id","approval":"bound-to-plan-and-source","source_sha":"git-commit","budget_s":7200,"jobs":[
 {"id":"plan","depends":[],"priority":1,"capability":"local-planner","model":"qwen3.5:9b","resources":["gpu"],"estimate_s":60,"max_attempts":2},
 {"id":"check","depends":["plan"],"priority":1,"capability":"trusted-dotnet","resources":["cpu","isolated-worktree"],"estimate_s":30,"max_attempts":1,"gate":"exit-zero-and-shift-marker"}]}
```

Estimates are illustrative. Reject cycles and missing inputs. Dispatch eligible tasks by priority and age only if time and memory reserves fit. Share one exclusive GPU lease across Ollama, ComfyUI and GPU rendering until unload is confirmed. Admit parallel CPU tests and documentation only on disjoint outputs. Keep existing thermal, disk and memory limits. Use per-machine, profile and stage medians plus an upper-percentile reserve from actual runs. Record queue wait, allocated budget and monotonic execution time separately. Time the entire tool process tree. Resume only if source, approval and input hashes still match. Morning reports should include stage evidence, remaining blockers, resource peaks, elapsed versus estimated time and exact reproduction inputs.

Keep one persistent task owner. Route requirements to a planner, constrained cases to a test writer, compiler evidence to a reviewer, and classification to a small model selected after measurement. No model can approve changes or choose commands. [Ollama structured output](https://docs.ollama.com/capabilities/structured-outputs) fits bounded proposals. [LangGraph checkpoints](https://github.com/langchain-ai/langgraph/blob/main/libs/checkpoint/LICENSE) are MIT licensed and worth considering for branching recovery. [Aider](https://github.com/Aider-AI/aider/blob/main/LICENSE.txt) supports local model editing but requires a separate restricted worktree and review boundary. No new runtime dependencies adopted. Verify the exact distribution, dependencies and model licences before bundling.

### Game status

- Movement and Host/Join have earlier Linux evidence on c77fe22. Doors, grabs and manifest sync were tested separately on 9e60d33, 4a3b662 and 20379c6. These checks do not establish one joined mission. Owner-driven player movement remains a trust limitation.
- [Run 50229273083](https://github.com/whkoerner/Containment-Shift/actions/runs/50229273083) on aedd98a passed IL2CPP hashes and failed the physical CharacterController traversal step. Preserve this failure until the exact room, seed and collider are isolated. No conclusion about the failing geometry from job status alone.
- [#20](https://github.com/whkoerner/Containment-Shift/pull/20) astra/shift-completion 06b88d165a6783fc44b02c6e3cd587fa97c941e5 builds on Sol’s e003c8c5d4eb7be47e0c3334a97c10837464d597. Unity 6000.6.7f1 menu **Tools → Containment Shift → Play coolant shift**. Start a shift, follow numbered adjacent rooms, bypass or collect a kit and isolate, patch and reopen the main, wait for heat to drop, reset a trip at the gauge, then extract. Travel takes ten simulation ticks. Unsupported facilities are skipped within a 32-layout search. Stable station IDs bind to manifest cells. The editor uses room presence, never trust client room IDs on a server.
- **PASS** Linux .NET 8.0.419, NUnit 3.14. From project root run `dotnet run --project tools/procgen/tests -c Release -p:NUnitDll=/absolute/path/to/nunit.framework.dll`. 35 passed including heat and mass replay. 256 layouts yielded 198 bypass missions, 104 also repairable, 58 equipment skips. 64 starting indices exercised adjacency, authority checks, trip recovery, extraction and restart. The new adapter keeps the existing 10 Hz power, flow, leak and heat model. No new pressure solver or geometry hash change.
- [#21](https://github.com/whkoerner/Containment-Shift/pull/21) astra/shift-lab 330a7088ded9360bd053563438286fe7683d6a96. Clean checkout repeated 35/35. `python -m unittest discover -s tools/shift_lab` passed 3/3. `python tools/shift_lab/trial.py ../new-trial --fixture` generated, compiled and ran C# seed 4925284587757199201 in 3.429 s of 120 allocated. Receipts and source remain outside Unity. The only inputs the model selects are two validated integers. One malformed proposal retry, no reroll after a real regression. On an idle laptop with private Ollama available the optional --approve-local mode replaces --fixture. No real model test here. This is a standalone experiment, no Studio scheduling, arbitrary patching or automatic resume.
- **NOT RUN** Unity compilation of the new Editor window, first-person play, multiplayer shift, Windows and live inference. No merge or deployment. Revert by leaving these branches. No scenes changed.

### Next executable work

Claude should run the negative probe after repairing job recovery. Sol or Astra should reproduce #17 traversal before binding a server-side raycast, distance and actor check to ShiftRun. Publish the last coherent snapshot for late join and verify extraction with two players. Preserve the generator streams. For creatures, begin with one host-owned investigate/search/retreat state machine using noise events, last-heard rooms and traversable portals. Use separate perception, movement and attack settings for Bellows, Marionette, Grinning Widow and Familiar. Reserve utility scoring for competing stimuli and behavior trees for complex action sequences. No frame-by-frame inference. Current placement and playground animation do not implement runtime AI.
