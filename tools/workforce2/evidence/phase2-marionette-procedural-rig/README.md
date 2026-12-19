# CS-0003 Marionette - rigging/animation pipeline on a PROCEDURAL STAND-IN (sandbox only)

Evidence type: **sandbox Blender 5.3.1. The meshes are procedural stand-ins built from the brief's proportions (tests/fixtures/make_marionette_proc.py), NOT generated candidates.
No concept image exists and the laptop has no text-to-image model, so no TRELLIS generation was run. This is not production art, not Unity, not hardware.**

Reproduce: `blender -b --factory-startup -P tests/fixtures/make_marionette_proc.py -- m.glb A` then
`blender -b --factory-startup -P blender/rig.py -- req.json out` with `{"source":"m.glb","out_name":"m","template":"humanoid","forward":[0,-1,0],"crotch_z":1.10,"clips":"all"}`.
crotch_z was SUPPLIED (detection fails on hollow surface-only meshes); forward was supplied too.

See rig_report_{A,B,C}.json for every measured number. Summary and failures are reported, not hidden:
- A: 17/20 deformation tests pass (fail: finger curl both hands - stretch ~5x and self-intersections; right shoulder raise stretch 1.80 vs limit 1.8); clips 6/8 (walk foot slide 4.4 cm vs 3.0, run fails).
- B/C: see their reports.
- No texture, UV or PBR work was done on these stand-ins; LOD skeleton transfer was exercised only on the synthetic humanoid earlier if at all (see report lod_rigs).
- Digitigrade legs are rigged with the human leg template (IK in clips assumes a human leg), which is why walk/run are worse than on the human fixture.
