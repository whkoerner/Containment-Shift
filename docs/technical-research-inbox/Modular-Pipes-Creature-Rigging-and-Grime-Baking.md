# Modular pipes, creature rigging and industrial grime baking
Owner-supplied candidate Asset Studio workflow; untested.

## Modular flux pipe kit
Use meter-scale grid and increment snapping with absolute grid snap. Straight pipe: 2m length, .25m radius, 16 sides, remove end caps and Solidify .04m wall thickness. Extrude enlarged end rings into flanges; four independent six-sided hex bolts per flange, with pivots and insertion axes for PipeBolt interactions. Elbow: 16-vertex circle radius .25m, spin around cursor 1m away, 90 degrees, six steps. Valve wheel: torus 16 major and eight minor segments, three cylinder spokes, origin at axle center.

## Stylized creature modeling and rigging
Prioritize elongated limbs, hunched silhouettes and luminous eyes. Merge plane vertices to center, extrude skeletal edge graph, Mirror then Skin modifier; adjust skin radii using Ctrl+A in edit mode. Subdivision level 1, apply evaluated geometry, candidate Decimate ratio .4 and approximately 5,000 triangles. Create armature with spine, neck and limb bones; parent mesh with automatic weights. FBX export Mesh and Armature, disable Add Leaf Bones.

## Procedural industrial materials
Smart UV Project island margin .02. Noise scale 12/detail 8 through rust-brown/steel-gray ColorRamp to base color; AO through ramp multiplied with color for crevice grime; second noise/ramp controls roughness. Cycles GPU Compute, active unconnected 1024x1024 image texture as bake target. Diffuse bake with only Color enabled, save Pipe_Albedo.png; repeat roughness bake and export maps to Unity.

## Review and Studio automation
- Define typed flange sockets, centerline dimensions, compatible bolt patterns and local axes; validate actual endpoint grid alignment, elbow thickness, manifold geometry and fracture readiness. Preserve independent moving parts across LODs.
- Skin/decimate workflow is a starting point, not guaranteed clean deformation topology or 5k triangles. Validate joint loops, weights, symmetry, bind pose, deformation and rig compatibility; preserve topology for blendshapes. Avoid blindly decimating rigged meshes.
- Validate UV padding in pixels, texel density, bake coverage and texture utilization. Use separate bake targets per channel, correct color spaces, metallic and normal maps as needed. URP Lit typically expects smoothness (inverse roughness), packed according to material configuration.
- Avoid double-counting AO in albedo when separate AO maps are used. Verify procedural grime scale and appearance under actual Unity lighting; do not assume Cycles GPU availability.
- Preserve source modifier stacks and procedural materials; export evaluated copies. Verify pinned Blender/Unity FBX rig settings independently of static mechanical presets.
- Candidate regression fixtures: straight/elbow/valve kit with functional bolts, stylized rigged creature with deformation tests, industrial PBR bake with coverage and Unity material checks.
- No production code, assets or settings changed; no tests performed.
