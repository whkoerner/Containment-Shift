---
id: R-0001
name: Quadric LOD decimation from the clean high poly
purpose: Reduce generated meshes to LOD triangle budgets while preserving silhouette and features.
categories: [creature, character, prop, any generated organic mesh]
triggers: any refine LOD whose source exceeds its triangle target
inputs: cleaned high-poly mesh (Blender object), target triangle count
outputs: new mesh object at the target (+-0.1% measured), smooth-shaded
prerequisites: fast-simplification installed in Blender's Python (Install-Vendor.ps1)
versions: Blender 5.3.1 / Python 3.13; fast-simplification 0.2.0
dependencies: numpy (bundled with Blender)
licensing: MIT (pyvista/fast-simplification; sp4cerat Fast-Quadric-Mesh-Simplification). See Vault/Dependencies.md
tool: tools/workforce2/blender/refine.py decimate()
parameters: target_tris; agg=7
defaults: each LOD is decimated from the high poly, never from a lower LOD
limitations: no UV/attribute preservation (LODs are unwrapped and baked afterwards); noisy sources keep their surface noise
incompatible: Blender DECIMATE COLLAPSE on noisy TRELLIS surfaces stalls (CS-0010: 22.8k for any target) and shreds the shape. It is kept only as a fallback.
performance: 200k -> 18k tris in < 1 s
validation: refine lod_guards flags a LOD > 10% over target as decimation_stalled (approval blocker)
regression_tests: tools/workforce2/tests/test_decimation_guard.py; blender/vendor_check.py (healthcheck)
sources: Garland & Heckbert 1997 (quadric error metrics); https://github.com/pyvista/fast-simplification
status: production_validated
history: 2026-12-19 adopted (CS-0010); 2026-12-19 tolerance 25% -> 10%; LOCAL Studio jobs CS-0009/CS-0010 hit targets exactly
---
Quadric error decimation keeps ears, face and legs where collapse decimation destroyed them. If the vendor package is missing, refine records `decimator: blender_collapse`, and any stalled LOD blocks approval.
