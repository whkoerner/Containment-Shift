# Stylized low-poly tools and pre-fractured infrastructure
Owner-supplied candidate Asset Studio workflow; not tested.

## Modeling
Chunky silhouettes, exaggerated bolts, triggers, gauges and socket rims for dark environments. Start with cubes and 12–16 vertex cylinders; use one or two bevel segments. Avoid unnecessary subdivision. Suggested budget below 10,000 triangles, subject to asset class and LOD.

## Palette materials
Shared 256x256 PNG with hazard yellow, rusty iron, rubber and green/red gauge swatches. Single shared material; project UVs and collapse islands onto swatch centers for flat color. Use flat/faceted shading or appropriate smooth-by-angle and weighted normals for curved parts. Separate moving parts, place origins at mechanical pivots, apply scale and validate FBX Apply Transform export.

## Fracture workflow
Enable/install Cell Fracture for the installed Blender version. Make a 16-sided open-ended cylinder with applied Solidify thickness .05m and closed wall rims; verify watertight manifold material volume. Duplicate intact version and export Pipe_Intact.fbx. Fracture copy using source limit 8–12, noise .5, margin .002, collection Fractured_Pipe. Export shards only as Pipe_Fractured.fbx after scale application. Unity prefab: child rigidbodies and convex mesh colliders; assign fracturedPipePrefab. Suggested cosmetic debris cleanup after 6s.

## Automation and review
- Cell Fracture availability varies by Blender version; may require installing an extension. Verify license and version. Source limit is not a guaranteed final shard count.
- Validate manifold geometry, fracture interior materials, shard volume, pivots, collision hull complexity, mass and initial overlaps. Thin hollow pipes may need special fracture treatment.
- Palette UV collapse is suitable for flat swatches but not unique baked normals/AO or conventional texture atlases. Use padded swatches, appropriate filtering/mips and separate material channels for metalness, roughness and emission. Do not overwrite existing PBR UVs.
- Shared materials do not automatically guarantee batching; benchmark draw calls, shader variants and LODs. Triangle budget is a candidate, not a universal quality gate.
- Preserve mechanical metadata and pivots across LODs and export; validate experimental Apply Transform with pinned tools.
- Separate cosmetic rubble from authoritative structural collision; pool or clean debris without deleting persistent gameplay state. Prefer simple convex proxies where possible.
- Test representative drill, wrench, socket, pipe and wall assets in actual Unity URP flashlight lighting; compare silhouettes, shading, texture quality, triangle counts, fracture and performance.
- No production code, assets or export presets changed; no tests performed.
