---
title: Workforce Phase 2 handoff
date: 2026-12-18
owner: Claude (local workforce)
---
# Workforce Phase 2 handoff
Branch `claude/local-workforce-v2`, head `867165c` (check live). Everything below is sandbox evidence unless stated.

**Changed:** `tools/workforce2/blender/{qa_mesh,refine,rig,rig_lib,clips,room_kit,room_assemble,room_qa}.py`, `app/{worker,comfy_worker}.py` (cancel), `studio/{server.py,ui/index.html}`, `tests/test_studio_ui_browser.py`, fixtures `tests/fixtures/make_{humanoid_fixture,marionette_proc}.py`, evidence folders `evidence/phase2-*`.
**Reproduce:** commands are in each evidence README.
**Limitations:** see CurrentStatus update of 2026-12-18. Rig landmark detection needs `forward` and, for hollow surface meshes, `crotch_z` supplied; digitigrade legs use the human leg template; finger curl fails on fused/close fingers; skinning is linear (no corrective shapes).
**Remaining:** concept image for CS-0003 then hardware smoke test; v2 on a01; repair/retopology module; QA persistence in worker; quadruped template test on Bellows; Unity import tests; modular-room validation against live ProcGen manifest; 8-hour unattended run.
