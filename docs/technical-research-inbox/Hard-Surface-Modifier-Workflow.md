# Hard-surface modifier workflow
Owner-supplied candidate Asset Studio research; untested.

## Non-destructive modeling
- Mirror modifier with clipping and merge enabled for symmetric drill casings, tools and walls.
- Angle-limited Bevel modifier with two segments, followed by Weighted Normal with Keep Sharp where appropriate.
- Array (Fit Curve) followed by Curve modifier on a short pipe segment and Bezier path for routed infrastructure. Validate deformation axis, spacing and bend radius.

## Modeling operations
- Inset (I) and Extrude (E) for recessed panels, vents and bolt housings.
- Loop Cut (Ctrl+R) for grips, ribs and supporting loops.
- Bridge Edge Loops (Ctrl+E menu) for connecting circular sections; adjust cuts and smoothness.
- Dissolve Edges (Ctrl+X) for removing unnecessary loops without opening holes.
- Linked duplicates (Alt+D) of low-poly 6–8-sided fasteners; Face Project snapping with rotation alignment for surface placement.
- Prefer quads during editable modeling where practical; triangulate and validate export meshes.
- Face Orientation overlay and Shift+N recalculate normals for exterior surfaces.

## Studio automation and review
- Preserve editable modifier stacks in source files; evaluate/apply on export copies. Choose modifier order per asset, not universally.
- Mirror clipping constrains seam vertices; merge tolerance and geometry must be correct to weld them.
- Use typed pipe centerlines and fittings; curved arrays can distort flanges and produce overlaps or disconnected shells. Validate sockets, clearance and manifold geometry.
- Floating detail is suitable for visual meshes but may need separate collision, baking and detachable-part metadata. Linked instances do not guarantee Unity batching.
- Check bevel width, normals, shading, UVs, material assignment, triangle budget, mechanical pivots and LOD consistency. Red face orientation may be expected when viewing a surface from its back; validate intended exterior orientation.
- Prefer deterministic triangulation before baking/export to avoid tangent and shading discrepancies.
- Test representative tools, pipes and room modules in Unity URP. No production assets, code or settings changed; no tests performed.
