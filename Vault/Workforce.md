---
title: Local AI Workforce 2.0
project: Containment Shift
updated: 2026-12-17
owner: Claude (claude/local-workforce-v2)
---

# Local AI Workforce 2.0

**Status (2026-12-17 22:50 PT): Steps 1-2 inspection and backup done. Nothing installed, retired or tested yet. Next: Step 3 (official Blender MCP).**

## What was done (2026-12-17 ~20:50 PT)
- Step 0 done: vault read from `sol/vault-procgen-profile-cooling` (newest copy; `main` has no Vault). Open PRs seen: #3-#16, all draft except #3. PR #4 (`feat/local-workforce-20261030`) is the old workforce: Windows `.cmd` installers, `workforce-runtime.yml`, `AGENT_HANDOFF.md`. Not yet inspected on the laptop.
- Laptop identified by the desktop app as `wyatts-laptop`, Windows x64. Hardware (RTX 5070 Ti, VRAM, RAM, disk) NOT verified.

## Access method now working
- Desktop folder `Desktop\ContainmentShift-Workforce2` is connected (file read/write only; `device_bash` is a Linux VM, not Windows).
- Windows commands run only via scripts I write into that folder and launch by double-clicking in File Explorer (user granted click-only Explorer/PowerShell access). Output is read back from `reports\`.

## Step 1 findings (verified by `Inspect-System.ps1`, 2026-12-17 22:32 PT)
- Windows 11 Home build 26300; Acer Predator PHN16S-71; Core Ultra 9 275HX; RAM 31.4 GB (15.8 GB free); C: 264 GB free.
- GPU: RTX 5070 Ti Laptop, **12,227 MiB VRAM** (not 16 GB), 9.6 GB free at idle, driver 610.91.
- Ollama 0.40.23 at `%LOCALAPPDATA%\Programs\Ollama`; API answers on 127.0.0.1:11434 but the listener is `::` (all interfaces). To be restricted to localhost. Models: qwen3.5:9b, qwen2.5-coder:14b, qwen2.5:7b, qwen3:8b, gemma4:26b, gemma4:26b-a4b-it-qat, plus old `containment-*` derived models (not removed).
- Blender 5.3 at `C:\Program Files\Blender Foundation\Blender 5.3`; config dir `%APPDATA%\Blender Foundation\Blender\5.3`.
- Python 3.15.2, Git 2.56, uv 0.13.6, Node 26.13, gh 2.103; Unity Hub with Editor 6000.6.7f1. Claude Desktop is the MSIX build 19.39161.1; Claude Code CLI not on PATH (`~/.claude` exists).
- `ContainmentShift-Blender-MCP-Setup.zip` not found in Downloads, Desktop or Documents (depth 3).

## Step 2: old workforce (PR #4) inventory and backup
- Components: git worktree `Documents\ContainmentShift-Workforce` (linked to `Documents\ContainmentShift-Unity`, do not delete), its `.workforce` state, `tools\workforce` scripts, `%LOCALAPPDATA%\ContainmentShiftWorkforce` (installation.json, setup.log), six desktop shortcuts in `Desktop\Unity`, derived Ollama models.
- Separate older agent `%LOCALAPPDATA%\ContainmentShiftAgent` and `Documents\ContainmentShift-AI-Playable` left untouched.
- No old workforce processes or scheduled tasks were running. Nothing stopped or removed.
- Backup: `Desktop\ContainmentShift-Workforce2\backups\old-workforce-20261217-2240` (136 files, 1.8 MB, sha256 list alongside). Rollback = nothing changed yet.

## Open blockers
- The official Blender Lab setup pages (blender.org/lab/mcp-server, projects.blender.org wiki) cannot be fetched by this session's web tool (robots disallowed). Install steps must come from the owner or the browser, not guesses.
## Not yet done
Steps 1-17 except Step 0. Acceptance tests: all NOT RUN.

## Update 2026-12-17 (late) - Workforce 2.0 worker built, hardware run pending
- Blender MCP (official v1.0.3) installed in an isolated profile; scripted MCP client test 7/7 PASS on the laptop (RTX 5070 Ti, 12 GB VRAM). Claude Desktop/Code config NOT yet connected.
- Ollama benchmark on laptop: run 1 hung (no tool timeout) after qwen3.5:9b t1-t2 (~67-70 tok/s, 9.2-9.4 GB VRAM, model-written Blender code mostly erroring). Decision: unattended production uses structured numeric specs + trusted generators only, not model-written code or the MCP socket.
- Built (branch `claude/local-workforce-v2`): `tools/workforce2/` worker.py (Ollama direct API, vision reference analysis, spec validation, bounded repair, reference comparison, supervisor package), blender/gen.py (families: machinery, modular_wall), blender/validate.py (export->reimport checks), concepts.py (hash-bound owner approval), wfdb.py (SQLite queue with restart recovery), import_concept.py, Approve-Concept.py (human-run), Start/Stop-Workforce.ps1, SUPERVISOR.md.
- Tested ONLY in a Linux sandbox with the bpy 5.3.1 wheel and a FAKE LLM (4 software tests: unauthorized rejected, outdated approval rejected, repair loop, bounded failure skipped, unsupported blocked, restart recovery). NOT hardware tests; no real Ollama run of the worker yet.
- Deployed to laptop folder `ContainmentShift-Workforce2` with 3 disposable concepts (pump, wall, unauthorized). Preliminary approvals for owner concepts remain creative feedback only.
- Blocker: laptop screen locked; Windows launches need the user to unlock.
- Next: unlock -> stop hung benchmark processes -> lock Ollama to 127.0.0.1 -> run worker `--once` with real Ollama on disposable concepts -> acceptance tests -> overnight run.

## Update 2026-12-18 - worker acceptance on the laptop (real Ollama + real Blender)
Evidence: `tools/workforce2/evidence/acceptance-run-20261218/`. Hardware: RTX 5070 Ti laptop (12 GB), Ollama 0.40.23 private instance on 127.0.0.1:11435 (cloud off), Blender 5.3.1 headless, qwen3.5:9b for vision + planning.
Passed on real tools: concept import; approval check (TEST-UNAUTHORIZED-001 rejected: no approval.json); Ollama interprets a reference image (TEST-PUMP-IMG-001) and a written description; structured spec; Blender builds a pump (machinery family, ~1.5-1.7k tris) and a modular wall (204 tris); previews rendered; FBX export + clean-process reimport validation; second worker run kept task states (no rework); supervisor package written; ran with no Claude involvement. ~12-20 s per asset.
Findings: (1) loose schema -> model omitted params (fixed: strict per-family schema, family chosen first). (2) Model arithmetic unreliable for dimension fitting (pump failed 3/4 repair tries) -> deterministic `fit_params` solver (predictor verified against real bpy geometry) now fits dimensions; LLM keeps family/colour/feature choices. (3) image-vs-spec dimension conflicts are flagged by the model but resolved by required dimensions. (4) Reference comparison score is a preliminary 1-5 opinion only (pump 4/5).
Not yet tested on hardware: outdated-approval case with real files (sandbox only), real crash/restart mid-task, Start/Stop/Pause/Emergency scripts, thermal pause, overnight run, organic/creature modelling (flagged unsupported by design), Claude Desktop/Code -> Blender MCP config, Ollama still listening on all interfaces (user instance), old PR #4 retirement.
Owner-preliminary concepts (Surveyor, Pressureborn, Deep Coolant Plant, Research Wing, Technician, Industrial Coolant Pump) are NOT production-approved; no overnight production launched.
Continue: `python tools/workforce2/app/import_concept.py <Concepts> <ID> ...`, owner runs `Approve-Concept.py`, `Start-Workforce.ps1`. Config: `tools/workforce2/config.json`.

## 2026-12-18 (late) — Workforce 2.0 hybrid pass (tested head: see PR #19)
- Baseline regression checkpoint: commit 49c58b40da2b3aa991940048594c77e61844229a (worker accepted on real hardware). Python bytecode caches removed and ignored.
- **Real Windows reliability tests** (laptop, real Ollama/Blender/processes; thermal/disk/RAM limits via controlled test sensor values, GPU never heated): startup, pause, resume, safe stop, emergency stop, unexpected termination, restart recovery, interrupted-Blender recovery, outdated/unauthorized approval rejection, bounded retries, Blender timeout, duplicate prevention, max runtime, storage/memory/thermal limits, real GPU monitoring, independence from Claude: all PASS after fixing 3 defects found by the run (env overrides unwired, recovery unlogged, harness pipe hang). Evidence: tools/workforce2/evidence/reliability-windows-20261218/.
- **Ollama**: worker uses a private localhost-only Ollama on 127.0.0.1:11435 (cloud off). The user's own Ollama (11434) was listening on all interfaces because the Ollama app's "Expose Ollama to the network" switch was on; it is now off (verified listener 127.0.0.1:11434; 11 models still visible; weights untouched). Backups in backups/ollama-lockdown-*. Firewall rules left as is.
- **Blender MCP (official Lab v1.0.3)**: localhost-only bridge verified earlier by scripted client (7/7). Claude Desktop config entry `blender` added (backup made); NOT yet verified from a real Claude client — requires the user to restart Claude Desktop. Unattended models never use MCP or execute_blender_code.
- **Free asset library**: 16 CC0 Poly Haven assets (10 models, 6 materials) with license records, hashes, Blender-measured metadata; originals not in git. Not acquired: Quaternius, Kenney, Mixamo, ambientCG, Sketchfab, Unity Asset Store.
- **Hybrid Method A** (modify existing, structured ops): 3 of 3 candidates valid for 3 requests (drum/cabinet/trolley); no-match request correctly routed away. See tools/workforce2/HYBRID.md and evidence/hybrid-20261218/.
- **Not done / next**: batch importer + batch approval; image-to-3D test; rigged humanoids; expanded generators; modular kits vs Sol's specs (read vault #17/#18 first); hourly Claude review; 8 h run; retire old PR #4 workforce (inventory + backup exist, nothing removed); Claude Desktop restart to load Blender MCP. Preliminary approvals (ENT-001/002, ENV-001/002, PLY-001, EQP-001) remain preliminary; no final assets manufactured from them.
- **Update (01:15): real Claude→Blender MCP verified.** After the user restarted Claude Desktop, the official Blender MCP tools appeared in a live Claude session and worked against the isolated headless bridge (127.0.0.1:9876, launchers 16/17): inspected scene, read object detail, modified a disposable cube (scale), applied a material, saved .blend, exported FBX, rendered a preview. Bridge stopped afterwards. Evidence: ContainmentShift-Workforce2/reports/claude-mcp-verify/. Unattended Ollama production still does not use MCP.

## 2026-12-18 (03:15 PT) — ComfyUI Visual AI Production Engine (tested head: 30be23f; verify with PR #19)

Evidence classes are kept separate. **Hardware** = ran on the owner's RTX 5070 Ti Laptop. **Sandbox** = cloud container, software only.

**Installed (hardware):** isolated portable ComfyUI 0.49.0 at `ContainmentShift-Workforce2\comfyui\portable` (Python 3.13.14, torch 2.14.1+cu130, CUDA 13.0, arch list includes sm_120, GPU matmul OK, frontend 1.61.21, templates 0.11.135). Started by `Start-ComfyUI.ps1` with `--listen 127.0.0.1 --disable-api-nodes --disable-auto-launch`; listens on localhost only; paid API nodes/cloud execution off; no custom nodes (native `comfy_extras` TRELLIS.2 nodes; 720 nodes in `/object_info`). Launchers 22 (install), 23 (probe), 24 (Bellows benchmark).

**Workflow (hardware):** `comfy/workflows/trellis2_image_to_mesh.api.json` (sha256 prefix 32ff7a1355fd), the TRELLIS.2 branch of the official "Pixal3D & TRELLIS.2: Image to Model" template plus ComfyUI remesh, decimate, smooth normals, paint. The adapter pins the hash and allows only validated slots.

**Benchmark, Bellows reference (TEST-ENT-001, disposable practice asset):**
| run | generation | peak device VRAM | output |
|---|---|---|---|
| v1 (raw mesh) | 58.2 s | 10,956 MiB | 2.84 M tris, non-manifold, not usable |
| v2 (remesh/decimate in ComfyUI) | 60.1 s | 11,293 MiB (idle desktop ~2.0-2.3 GB) | 199,992 tris vertex-coloured GLB |
VRAM after `/free` 1.9 GB; after server stop 1.7 GB. Blender refine (**sandbox bpy 5.3.1, not yet the laptop's Blender**): 30,000 tris LOD0 (LOD1 15k, LOD2 6k), 0 non-manifold edges, 1 component, 2048 baked base colour, FBX/GLB/.blend exported. Size 1.17×2.57×1.35 m vs 1.4×2.4×1.2 m expected (about 17 % off in width); forward axis unverified; unrigged. Previews show a spined quadruped with ringed maw and claws (follows the reference sheet). Evidence in `tools/workforce2/evidence/comfyui-bellows-v2`. Large GLBs and weights are not committed.

**Bellows conflict:** the written spec (2.8×1.0×1.4 m, no spikes/big teeth) disagrees with the reference sheet (quadruped, dorsal spines, claws). Decision: follow the reference sheet because it is the owner's approved visual. The concept.json revision recording this is NOT yet written.

**Licences (checked 2026-12-18):** Comfy-Org TRELLIS.2 repackage MIT (base microsoft/TRELLIS.2-4B; ComfyUI's native implementation replaces non-commercial nvdiffrast/nvdiffrec). Comfy-Org MoGe MIT. Comfy-Org BiRefNet MIT. Pixal3D code MIT with third-party NOTICE; upstream TencentARC/Pixal3D weights are gated with an EU-disallowed flag, so **Pixal3D weights were not downloaded** pending owner decision. TripoSG, TripoSR, SF3D, SPAR3D, Hunyuan3D, PartCrafter and ComfyUI-3D-Pack are NOT evaluated. A model being in ComfyUI is not evidence of commercial permission. Owner should still review the TRELLIS.2 licence before shipping any generated asset.

**Worker integration (sandbox test only):** `app/comfy_worker.py`; same SQLite queue and approval gates (no second queue). Engine `auto|modify|parametric|comfy_i2m|comfy_mv|hybrid` (config or concept field; `auto` falls back to ComfyUI when no parametric family can represent the concept and a reference image exists; `comfy_mv` is not implemented). Per candidate: unload workforce-owned Ollama, run pinned workflow, store prompt id in `tasks.comfy_prompt_id`, `/free`, stop own server, trusted Blender refine, validate, write `asset_record.json`. Lower-memory retry (fewer steps, remesh 512, 120k faces), cancel via queue delete plus interrupt, stale prompt cancelled on recovery. Tests: 5 adapter tests, 1 worker integration test with real bpy refine, plus the 5 worker and 6 Studio sandbox tests, all passing in the sandbox.

**Studio:** engine selector, ComfyUI status (current node/progress/model/GPU memory from the worker status), Open ComfyUI, Open Blender, Stop ComfyUI (own pid only), emergency stop also stops own ComfyUI. Settings validate the engine; bounds and approval gates unchanged. NOT run on the laptop (the Studio app and the 21-check acceptance test still await the owner's go-ahead).

**Not done / limits:** no real worker-driven ComfyUI task on the laptop yet; refine not yet run in the laptop's Blender; no export/reimport or Unity check; no multi-view; Maintenance Node and Industrial Coolant Pump not benchmarked; no auto-rigging; image-model meshes are unreviewed and not game-ready; sandbox tests are not hardware tests; Claude CLI absent on the laptop; old PR #4 workforce not retired.

**Next executable tasks:** (1) record the Bellows concept revision; (2) approve a disposable concept and run one worker-driven ComfyUI task on the laptop; (3) run refine with the laptop's Blender and reimport the FBX/GLB; (4) owner decision on Pixal3D gated weights and multi-view; (5) benchmark Maintenance Node and Coolant Pump across engines; (6) owner go-ahead for the Studio acceptance test.

## 2026-12-18 (10:10 PT) — Local Asset Studio implementation and production readiness (Claude; owner assignment 04:00 PT)
Ownership per the owner: Claude owns local Workforce 2.0, Asset Studio, Ollama, ComfyUI, Blender MCP, laptop tests and overnight production. Astra owns gameplay, Unity architecture and advanced algorithms; Sol is inactive. Astra's WF2-Q01/Q02 claims (26662c8, a8b8072) contain no implementation, and Astra stopped on its usage limit. See [[Handoffs/2026-12-18-claude-workforce-local]].

**Hardware-verified (owner's laptop):**
- Asset Studio acceptance **23/23 PASS** (evidence/studio-acceptance-windows-20261218; run 2 at deployed f9b6e45). Run 1 found a real defect: Start hung for 90 s because the worker inherited the app's output pipe. Fixed in 1a8f9d5.
- Worker-driven ComfyUI production ran twice on hardware: the owner's CS-0002 run at 03:12 and the acceptance board run at 04:23. Peak device VRAM was 10.7-11.6 GB, and each attempt took 56-96 s.
- Reference isolation works on hardware: the board split into clean single-creature crops, and each attempt produced 1 body that the Ollama judge rated 4-5/5. Size checks failed only because of the yaw bug below.

**Root causes found and fixed (sandbox-verified on the owner's files; laptop rerun queued as tasks 7 and 8):**
1. Whole concept sheets went to TRELLIS.2, which modelled 8-9 creatures in one scene. That caused the "unnecessary limbs" and "9 disconnected components". Fix: `comfy/tools/prep_crops.py` + `bg_mask` workflow.
2. refine.py ignored every rotation because glTF import uses quaternion mode. Image-made meshes also come out turned like the drawing. Fix: rotation mode + minimum-area yaw alignment + uniform scale that minimises the worst axis error. Never non-uniform.
3. Separate pieces are classified, not auto-rejected: attached teeth, claws and spines are kept; separate full-size bodies are repairable.

**New behaviour (deployed to the laptop at ae41e89, sandbox-tested; full laptop run pending unlock):**
- Quality profiles (fast 2, balanced 4, quality 12, maximum 30 attempts; up to 4 repairs; keep best + 1 meaningful variation). Rounds run generate → free/stop ComfyUI → Blender refine → Ollama judge → unload Ollama, and later rounds favour the best-scoring crop. A run stops early at score 5, or at score 4 once a third of the budget is spent.
- Category tolerances (preferred/provisional): organic 15/25 %, decorative 30/45 %, prop 10/20 %, machinery 5/8 %, architecture 3/5 %. These are proposals to coordinate with Astra. The auto router never sends modular architecture to image-to-3D.
- Every attempt is kept: `output/<id>/rev-NNN/run-*/attempt-NN/` (attempt.json, raw GLB, refined/, refined-rN/). Review folders are never overwritten (`awaiting_review/_history`). Failed runs still write asset_record.json.
- Asset Studio has a new "5 All outputs" tab. It lists every task, failed ones included, with the reference, isolated crops, raw/refined meshes and .blend files. Controls: View (in-browser), Open in Blender, Open folder, Copy path, Compare against reference, Repair existing candidate (queues a `refine` task; originals untouched). It also has quality level and attempts override settings and live attempt/best/reference/seed status. Extraction now ignores sheet headers ("CONTAINMENT SHIFT").
- Launchers 25 (start worker) and 26 (safe stop).

**Not done / limits:** rigging and animation (none; static meshes, shown as such); Maintenance Node and Coolant Pump practice concepts (no concept art on the laptop; TEST-PUMP/WALL parametric ones exist and were owner-rejected); free-library expansion; multi-view reconstruction; other image-to-3D models; Claude CLI absent, so hourly supervision = persistent packages (A19 verified); 8-hour overnight run not started; forward axis of creature meshes unverified (Unity +Z convention per PROCGEN_ASSET_INTERFACE needs a rule); laptop screen locked from ~09:45 PT, so the queued CS-0002 runs have not started.

**Next executable tasks:** (1) unlock → launcher 25 → tasks 8 (repair cand. 1) and 7 (12-attempt Quality run of CS-0002), then review the All outputs tab; (2) one sustained multi-concept unattended run; (3) Maintenance Node and Coolant Pump practice concepts; (4) forward-axis rule with Astra; (5) rigging trials (Rigify on the recovered Bellows) only after static quality is accepted.

### Update 2026-12-18 10:50 PT — Bellows on hardware (tested deploy 137cb61, ranking tweak 44e4ec3 deployed, not yet rerun)
- Original candidate 1 repaired in the laptop's Blender. It now has 1 body (was 9), 30k tris and 0 non-manifold edges. The originals are kept in awaiting_review/_history.
- New Quality run: 4 attempts across 3 reference crops at 60-98 s and 11.2-11.7 GB peak VRAM. Every attempt produced 1 body. 3 of 4 validated, and the run stopped early when the judge gave 5/5. Kept: attempt 3 (15 % size) and attempt 1 (hero view, 23 %). Evidence in tools/workforce2/evidence/bellows-cs0002-recovery.
- The laptop slept mid-run and both the worker and ComfyUI died. A restart recovered the task. Fixes: the worker requests no-sleep while running (ES_SYSTEM_REQUIRED, released on exit), generations time out after 10 minutes and restart only the worker's own ComfyUI, and launcher 27 stops a stuck own ComfyUI.
- Library: 30 more Poly Haven CC0 models fetched (46 registry assets). They have not been inspected in Blender yet (launcher 14).
- Open: LOD0 uses the config default of 50k tris because the concept has no max_triangles (the sheet says 15-30k), so the importer should carry the extracted budget. The colour-variation crops can win; 44e4ec3 now prefers the hero view on ties. Rigging and animation are not attempted, and forward axis is unverified.
- 10:55 PT: the 46-asset library (40 models) was inspected with the laptop's Blender (launcher 14). Every model now records measured dimensions and polygon counts in production-library/registry.json (kept outside git, CC0 licence records included). It is available to the existing library-first router (Method A).
