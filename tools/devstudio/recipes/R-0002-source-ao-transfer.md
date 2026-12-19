---
id: R-0002
name: Ambient occlusion from the source surface, transferred to every LOD
purpose: AO maps that do not darken as LODs get coarser.
categories: [any baked asset with LODs]
triggers: AO bake for any LOD
inputs: high poly (source), LOD with its own UVs
outputs: per-LOD AO texture (and the ORM / metallic_smoothness built from it)
prerequisites: Cycles; bake target VERTEX_COLORS supported
versions: Blender 5.3.1
dependencies: none
licensing: n/a (Blender built-in)
tool: tools/workforce2/blender/refine.py bake_high_ao() + bake_maps()
parameters: samples (32)
defaults: AO baked once per source with every other mesh hidden from rendering; EMIT transfer with the same bounded ray distance as base colour
limitations: AO resolution is limited by source vertex density (fine for 200k+ vertex TRELLIS meshes)
incompatible: baking AO selected-to-active onto each LOD with unlimited ray distance. The LOD and earlier LODs occlude the rays (CS-0010 AO 102/64/54/41 across LODs; repro sphere 0.79/0.40/0.24).
performance: about 1 s per source on the laptop
validation: AO mean must not depend on the LOD (spread < 0.1 on the repro sphere)
regression_tests: tools/workforce2/tests/test_ao_bake.py
sources: measured 2026-12-19 (Vault CurrentStatus)
status: production_validated
history: 2026-12-19 found in the Unity Playground screenshots (lower LODs progressively darker); fixed and verified in Unity (CS-0010, CS-0009)
---
AO describes the source surface, not the LOD, so it is computed once on the source and transferred like base colour.
