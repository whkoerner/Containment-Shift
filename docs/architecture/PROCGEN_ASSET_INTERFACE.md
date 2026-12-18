# Procedural facility asset interface

Handoff for Claude's Blender and local asset tooling. These dimensions describe the current gameplay placeholders. Budget proposals need measurement on the generated multiplayer scene.

| Surface | Interface |
|---|---|
| Room shell | Unity metres on a 1 m X/Z grid, Y up and +Z forward after import. Identity root rotation and scale 1. Set the module origin to its floor minimum corner. Keep the walkable surface at local Y=0 and the 0.20 m slab below it. Use the room footprint and manifest floor spacing. |
| Door portal | Use the manifest opening width. Current door generation uses 2 m. The lintel starts at 2.2 m. Set the door root at threshold centre, with +Z through the doorway and a child hinge pivot at the actual hinge. Keep jambs outside the clear opening and reserve the leaf's full swing. Preserve stair short-wall portals. |
| Stair shell | Leave both 1.6 m switchback lanes, the 1.5 m landing and the upper-flight slab opening clear. Treat the generated collision ramps and landings as gameplay collision. Fit decorative treads around them. |
| Equipment | Root at footprint centre on the floor. Keep the collider inside its assigned footprint. Place the interaction socket on the face toward the manifest's free access cell. Current placeholder equipment is 1.2 m tall with a 90% footprint. Preserve clearance to objectives and extraction. |
| Grab prop | Pivot near the centre of mass. Use one primitive or convex collision hull where feasible. Mass and server transform stay in Unity gameplay data. Preserve distinct rest and hold orientations. |
| Animator and materials | Give the door a separate moving leaf and authored open/closed transforms. Treat a gauge needle, valve handle and alarm indicator as independently driven children. Use separate shell, trim and indicator material slots only when they serve those functions. |
| Initial budget | Propose at most two materials per ordinary module, shared atlases, and primitive collision where possible. Measure the rendered facility, physics and network costs before establishing production triangle budgets. |

Use the Annex 1.8 m high, 0.30 m radius capsule for clearance validation. Validate against the generated room, open door, stair and access collider layout before replacing any game placeholder.
