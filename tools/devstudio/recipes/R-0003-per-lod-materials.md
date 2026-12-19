---
id: R-0003
name: One material and texture set per LOD in Unity
purpose: Correct textures on every LOD when each LOD has its own UV layout.
categories: [any asset whose LODs are unwrapped separately]
triggers: Unity import of a refined asset with LOD1+
inputs: per-LOD maps asset_LOD{n}_{basecolor,normal,ao,metallic_smoothness}.png
outputs: material per LOD (sRGB base colour; linear normal/AO/metallic-smoothness)
prerequisites: refine v2 (bakes every LOD)
versions: Unity 6000.6.7f1 (Playground, built-in Standard shader)
dependencies: none
licensing: n/a
tool: tools/workforce2/app/unity_bridge.py lod_maps(); unity_playground/.../PlaygroundBuilder.cs
parameters: none
defaults: a LOD with no maps of its own renders untextured, never with another LOD's UVs (warning shown)
limitations: Playground uses built-in Standard, not URP (the game). URP material mapping is still open.
incompatible: sharing LOD0's material across independently unwrapped LODs scrambles textures
performance: one extra material per LOD (draw calls unchanged, since one LOD renders at a time)
validation: LOCAL Playground autoshots per LOD, inspected by a person/model
regression_tests: tools/workforce2/tests/test_lod_correctness.py
sources: Vault Decisions D-Claude-2026-12-19b
status: production_validated
history: 2026-12-19 verified in Unity on CS-0010 and CS-0009 (all 4 LODs)
---
