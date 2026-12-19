# Depth passes, PBR conversion and safety posters
Owner-supplied candidate research; condensed and untested.

## Blender depth workflow
Enable View Layer > Passes > Data > Mist. Camera viewport display Mist shows range; World Mist Start 1m, Depth 25m proposed. Connect Render Layers Mist to compositor Composite Image, render and save DepthPass.png. Feed compatible ControlNet Depth in ComfyUI or AUTOMATIC1111. Prompt: dark industrial horror facility, glowing green pressurized pipes, volumetric fog, dramatic flashlight beam, gritty retro 3D aesthetic. Intended for capsule concepts, loading screens and posters.

## PBR workflow
Generate 1024x1024 seamless orthographic rusted steel grating albedo, even lighting and no shadows. Evaluate Materialize or ShaderMap for height derivation, tangent-space normal and smoothness generation. Raised metal bright in height; oily metal smoother than rust. Export maps and import into URP Lit.
Correction: pack smoothness into alpha of metallic or specular texture according to selected URP workflow; a standalone grayscale smoothness image is not directly equivalent to a metallic map. Normal texture import type Normal map; linear data for masks, sRGB for albedo. Verify actual map export options and licenses.

## Diegetic posters
512x1024 vertical retro corporate screenprint, distressed paper, engineer with wrench, slogan CONTAIN THE FLUX OR PAY THE PRICE. Blender plane matching image aspect ratio, two loop cuts for peeled corner, UV unwrap and texture. Proposed 5mm wall offset; test z-fighting at distance. URP Decal Projector alternative for hazard stripes, oil stains and warning numbers on pipes and rubble.

## Review and integration
- Mist is normalized distance with falloff, not necessarily the depth convention expected by a ControlNet model. Verify polarity, color management, precision and camera alignment; use linear EXR depth as source when appropriate.
- Derived height/PBR maps are estimates; validate seams, lighting contamination, normal direction and material response. Grating holes may need actual geometry or alpha clipping.
- Use editable typography for exact poster slogans; verify aspect ratio, UVs, readability and commercial rights. Decals require compatible URP renderer configuration and receiver materials; profile cost.
- Candidate Asset Studio capabilities: automated pass export, ComfyUI workflow manifests, seamless material generation, channel packing, poster templates and decal prefab validation.
- No production changes, generated assets or tests. Preserve existing Asset Studio ownership and geometry pipeline.
