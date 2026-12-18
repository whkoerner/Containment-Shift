# Phase 2: CS-0002 shading / LOD benchmark (sandbox bpy 5.3.1; NOT hardware, NOT Unity)

Inputs: the owner-reviewed Quality-run outputs for CS-0002 candidates `a03` (candidate_1) and `a01` (candidate_2): raw generator GLB, LOD0 (50k), LOD1 (25k), LOD2 (10k) exactly as delivered (pipeline "v1").
Tool: `blender/qa_mesh.py` (measured values only). Files: `qa_v1_all_lods_a01_a03.json` (unwelded first pass, kept for the record), `qa_v1_vs_v2_a03.json` (weld-aware).

## Where the defects come from (measured)
| Stage | Finding |
|---|---|
| Generation (raw GLB, 200k tris) | Clean: 1 component, 0 non-manifold, 0 boundary, 0 degenerate, consistent winding, mean dihedral 7.7 deg (a03) / 9.8 deg (a01), 1 self-intersecting face pair. Not the source of the visible triangles. |
| Export topology | glTF/FBX split vertices at UV seams: unwelded counts looked like 1,788 components and 26k boundary edges; after position-welding every LOD is watertight, 1 component. Not a geometry defect, but it made the first measurement misleading. |
| Decimation | LODs were decimated from the already UV-split LOD0. LOD2 (10k) has 2.3% (a03) / 3.8% (a01) of edges sharper than 90 deg and p99 dihedral 113-125 deg, all smooth-shaded with no normal map: visible faceting. |
| UVs | Smart UV at 66 deg on the noisy surface: 1,790 islands using only 26% (a03 LOD0) / 17% (a01 LOD0) of the sheet; 45-54% of the 2048 texture is empty black. LOD UVs came from collapse, so texel density spread grew 1.5x -> 3.5x (a03) / 3.9x (a01) and seam colour mismatch doubled (mean 2.8 -> 8.4 levels on LOD2). |
| Baking | Only base colour was baked. No normal map, so detail lost in decimation never returned; all faces smooth-shaded. |
| Materials | LOD materials share the LOD0 texture although the UV layout differs per LOD after collapse. |

## Change (refine.py pipeline "v2", default; "v1" kept for comparison)
Each LOD is decimated straight from the clean high-poly, unwrapped with a smoothed-proxy method (fewer islands, scale-equalised, packed), shaded by angle (sharp edges kept above 60 deg), and baked with its own base colour and tangent-space normal map (LOD0 2048, LOD1 1024, LOD2 512). LOD GLBs are exported next to the FBXs.

## Measured result (a03)
| | v1 LOD0 | v2 LOD0 | v1 LOD2 | v2 LOD2 |
|---|---|---|---|---|
| UV islands | 1788 | 868 | 1248 | 438 |
| Sheet coverage | 26.0% | 52.3% | 22.4% | 54.1% |
| Near-black texture pixels | 45.6% | 4.2% | 45.6% | 10.5% (512 px map) |
| Normal map | no | yes | no | yes |
| Texel density p5/p95 | 1.47 | 6.24 | 3.54 | 8.65 (cost) |
| Seam colour mismatch mean | 2.8 | 3.6 | 8.4 | 6.1 |

Visual comparison: `v1_vs_v2_lod_closeups.png` (Workbench textured left, Cycles lit right). The faceting on the belly in v1 LOD2 is gone in v2 LOD2. Not removed: texel-density spread increased; one dark triangular patch is visible on v2 LOD0 near the belly (likely a bake ray miss) and is not yet fixed.

Dimensions are unchanged (a03 15.4% worst axis error before and after).
Not tested: Unity import, in-engine LOD transitions, hardware re-run.
