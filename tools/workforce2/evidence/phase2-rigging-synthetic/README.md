# Phase 2 rigging pipeline — SYNTHETIC fixture, sandbox only

Evidence type: **sandbox bpy 5.3.1, synthetic humanoid fixture (not Marionette; CS-0003 brief was not delivered). Not hardware, not Unity.**

Reproduce: `python tests/fixtures/make_humanoid_fixture.py -- fixture.glb` (in Blender), then
`blender -b --factory-startup -P blender/rig.py -- request.json out_dir` with `{"source":"fixture.glb","out_name":"fixture","template":"humanoid","forward":[0,-1,0],"clips":"all"}`.

Measured (see rig_report.json): 53 bones incl. 5 fingers x 3 phalanges per hand, max 4 influences, ~3-6 s weighting on 193k verts.
Deformation tests: 12/20 pass. FAIL (linear blend skinning limits, no corrective shapes yet): shoulder raise/forward 90, hip flex 80,
finger curl 80 (edge stretch p99.9 2.0-3.2 vs limit 1.8; fused fixture fingers self-intersect). Dual-quaternion skinning was tried and was worse.
Clips: idle, turn, jaw_open pass; walk fails only on foot slide 3.12 cm vs 3.0 limit (IK-planted); run fails (slide 19 cm, penetration 4.8 cm);
attack/react/death fail edge-stretch (2.1-2.3). Quadruped template and LOD weight transfer are untested here.
