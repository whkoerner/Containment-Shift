# Application-first audit — 2026-12-18 13:10 PT (Claude)
Basis: code inspection of `tools/workforce2` at commit 1f3570c (grep of which scripts the worker/Studio actually invoke) plus what was executed this project. "Laptop" = the user's Windows machine. Classes: **A** integrated+tested through installed app on laptop; **B** integrated, not tested on laptop; **C** standalone script, not integrated; **D** performed manually by Claude; **E** sandbox only; **F** not implemented.

| Capability | Class | Evidence / note |
|---|---|---|
| Concept generation (SDXL) | C (+D) | `concept_gen.py` run on laptop via `.cmd` launcher 29 (real local execution), NOT wired into worker/Studio; image choice was relayed through chat |
| Local AI model execution (Ollama judge/planner) | B/A for earlier stages | earlier hybrid/reliability tests ran on laptop; not re-run on the new pipeline this session |
| TRELLIS 3D generation | B (worker `comfy_worker.py` uses it); Marionette run was C | Marionette A/C generated via `comfy_bench.py` launcher 30, NOT via Studio queue |
| Geometry repair (bounded repairs, non-manifold fix) | B (repair loop in comfy_worker) / non-manifold fix in refine.py v3 = E | v3 only run in sandbox |
| Retopology (quad / anatomy-aware) | F | decimation only |
| Mesh optimization (decimate, LOD targets) | B (refine.py called by worker) ; profile budgets = C (`opt_profiles.py` not read by worker) | v2/v3 ran in sandbox only |
| UV generation | B (refine.py) ; E for v2 on Marionette | |
| Texture baking (base colour, normal) | B ; AO/ORM = E | |
| Material generation | B (single baked material) ; roughness heuristic only | no true PBR |
| LOD generation | B (refine.py) ; Marionette LODs = E | |
| Automatic rigging | C + E | `rig.py` never invoked by worker/Studio; Marionette rigging done by me in sandbox (D/E) |
| Weight painting | C/E | automatic weights inside rig.py, not integrated |
| Animation generation | C/E | `clips.py` procedural clips, not integrated; 2/8 pass |
| Deformation validation | C/E | in rig.py, 12/20 |
| Animation validation | C/E | in rig.py/clips.py, 2/8 |
| Automatic repair and retries | B for geometry (repair rounds); F for rig/animation/optimization gates | |
| Modular environment generation | C/E | `room_kit.py`, `room_assemble.py`, `room_qa.py` sandbox scripts; no Studio path; Unity untested |
| Optimization reports | B (`/api/optimization_reports` + UI card, browser-tested in sandbox, 7/7) ; reports themselves produced by standalone `opt_report.py` (C) | |
| Asset approval / rejection | B/A for earlier stages (concept approval tooling) | |
| Unity-compatible export | E | GLB/FBX written; no Unity import test ever done |
| Progress reporting | B (UI/progress API sandbox browser-tested); laptop UI not re-tested | |
| Job cancellation / recovery | B (CANCEL control file, tests in sandbox) ; laptop untested | |

## Consequences
1. Nothing created for the Marionette this session came from a Studio job. All Marionette outputs are D/E/C evidence, not application evidence.
2. Gaps to integrate (priority): worker stages for rig -> deform test -> clips -> clip test -> LOD rig transfer; opt_profiles in refine call; qa_mesh + opt_report automatic after refine; concept generation stage and job creation from a brief; retry policy on quality gates; modular room job type; Unity export validation.
3. Next acceptance: fresh Marionette run submitted through the installed Studio on the laptop, no manual intervention; then the laboratory.

## Permanent operating requirement (owner, 2026-12-18)
The product is an autonomous asset production APPLICATION the owner operates alone. Claude's role is to build and improve the application, not to be the production workforce. All production tests must originate from the application (or its supported API/queue). Standalone scripts, sandbox results and manually repaired/rigged models are not evidence that the application works. The application must work without Claude, ChatGPT or any supervising agent; external-service dependencies must be named with cost and a local alternative. Local laptop execution and sandbox execution must always be labelled separately.

## Update 13:25 PT — first integration step (commit follows this note)
- `app/character_stage.py` + hook in `comfy_worker.process_comfy`: after a refined candidate validates, a concept with `rig_template` (or config `rigging.template`) is auto-rigged, deformation/clip tested, LOD skeletons transferred, with up to 3 bounded retries (default / tight_blend 0.7 / wide_blend 1.4) and a `character_report.json`. Unresolved rig failures are attached to the candidate as warnings. Class now **B (integrated, not tested on the laptop)**; verified only by a sandbox plumbing run on the Marionette A refine output (rigging ran, 53 bones, retries ran, best 12/20 deformation and 2/8 clips; retries did NOT improve results — the weight algorithm itself still needs work).
- Still C/E/F: concept generation stage and job creation from a brief, qa_mesh + opt_report auto-run, opt_profiles in refine, modular room job type, Unity export validation, retopology, quality-gate retries for optimization.
- The installed Studio on the laptop has NOT been updated to this code; installed-vs-repo verification still to do.

## Update 13:20 PT — installed Studio updated (LAPTOP evidence)
- Backup before update: laptop `backups/pre-update-20261218-210631` (config.json, studio, app, blender, profiles). Rollback = copy those folders back over the install and rerun `31 - Restart Asset Studio.cmd`. Production outputs, models and weights were not touched (code files only copied over). Laptop config differed from the repo only by the new `rigging` block (config.json diff checked).
- Deployed commit ad961b0 (VERSION.json written on the laptop). `31 - Restart Asset Studio.cmd` stops ONLY the Studio server process and relaunches it; the laptop wrote `reports/studio-restart.log` (stopped old pid 16352, started new) and `reports/studio-startup.json` (pid 40336, commit ad961b0, Python 3.15.2, port 8765). Class for version stamp + restart launcher: **locally validated (launch)**.
- System panel (version, restart-required, rigging flag, SDXL checkpoint, rollback copy) is implemented + sandbox browser-tested (7/7) but its on-screen rendering on the laptop is NOT yet verified: the Edge app window is read-only for computer use, so a human tap on the Monitor tab is needed for a screenshot.
- Not yet verified after update: worker connectivity, Blender/TRELLIS/Ollama availability from the new instance, regression check of existing features.
