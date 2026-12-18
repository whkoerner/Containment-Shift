# ComfyUI TRELLIS.2 Bellows benchmark v2 (real RTX 5070 Ti Laptop run + Blender refine)
Evidence class: hardware (ComfyUI generation on the user's laptop, 2026-12-18 02:50) + sandbox (Blender 5.3.1 bpy refine; NOT yet run on laptop Blender).
Disposable practice asset (TEST-ENT-001), not a game asset. Reference sheet followed over the conflicting written spec.
- ComfyUI 0.49.0 portable, torch 2.14.1+cu130, workflow trellis2_image_to_mesh sha256 32ff7a1355fd..., seed 56, 1024 target
- Generation 60.1 s, peak device VRAM 11,293 MiB (idle 2,026), after /free 1,923 MiB
- ComfyUI output 199,992 tris vertex-coloured GLB (6.0 MB, not committed)
- Blender refine: 30,000 tris LOD0 (LOD1 15k, LOD2 6k), 0 non-manifold edges, 1 component, 2048 base-colour bake, FBX/GLB/.blend exported
- Dimensions 1.17 x 2.57 x 1.35 m vs expected 1.4 x 2.4 x 1.2 (max axis error 0.166 m): approximate; unrigged; forward axis unverified
- Not verified: reimport of exported FBX/GLB, Unity import, visual fidelity beyond preview review
