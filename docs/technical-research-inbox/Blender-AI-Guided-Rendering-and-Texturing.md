# Blender and AI-guided rendering and texturing
Owner-supplied candidate research; condensed and untested.

## Geometry-first workflow
Keep gameplay geometry clean and editable in Blender; use AI for look development, textures, concept art, matte paintings, UI and promotional art. Reference reported 199,000-triangle mesh issue; not independently verified here. Prefer authored mechanical geometry for hero tools with moving parts, pivots and fracture requirements.

## ControlNet depth and normal guidance
Block out scenes with primitives, preserve camera and perspective, export Workbench reference plus depth/Mist and normal passes. Configure Mist Start/Depth for useful distance contrast. Feed into compatible Stable Diffusion/ComfyUI ControlNet workflows. Candidate outputs: engineer holding drill beside rupturing Flux pipe, Steam capsule concepts, safe-room safety posters, industrial atmosphere and background art.

## Camera projection
Render orthographic front view of control panel or bulkhead; img2img prompt: weathered industrial control panel, scratched yellow metal, hazard stripes, flat orthographic texture. Project from matching view onto mesh UVs, assign image texture. Candidate low-poly panel target approximately 50 triangles.

## PBR and denoising
Generate seamless 1024x1024 albedo for steel grating, cracked concrete and hazard-striped pipes. Evaluate Materialize, Adobe Firefly/Substance and open-source seamless diffusion models for texture creation or derived normal, roughness and AO maps. Bake and export Unity-compatible maps. Evaluate Cycles OpenImageDenoise at 64 versus 1024 samples for cinematic renders.

## Review notes
- ControlNet guidance is approximate, not a guarantee of exact geometry or camera fidelity. Verify depth polarity, normalization, normal coordinate conventions and model compatibility. Mist is not equivalent to metric depth.
- Projection requires matched camera, crop and UVs; inspect seams, side faces, distortion, text legibility and lighting baked into albedo.
- Derived PBR maps are estimates; validate tile seams, normal orientation, linear versus sRGB import, URP metallic/smoothness packing and physically plausible material response.
- Benchmark denoising quality and render time; the proposed >80% saving is unverified and scene-dependent.
- Evaluate commercial licensing, model provenance and Steam disclosure requirements before shipping AI-assisted assets.
- Do not categorically discard AI mesh generation: evaluate against topology, silhouette, UV, rigging, LOD and performance gates. Preserve existing Asset Studio/TRELLIS experiments and production branch ownership.
- Candidate Studio integration: reproducible camera/pass export, ComfyUI workflow manifests, projection baking, PBR validation and comparative render regression tests.
No production changes, generated assets or tests. Source ideas preserved as condensed documentation.
