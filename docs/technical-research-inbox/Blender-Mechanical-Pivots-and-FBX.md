# Blender mechanical pivots and FBX export
Owner-supplied workflow; candidate Asset Studio automation, not tested.

## Mesh separation
In Edit Mode hover over linked component, L selects linked vertices, P > Selection separates object. Repeat for moving and detachable parts; use descriptive names such as Tool_Body, Trigger, Battery_Detachable.

## Pivot placement
Select hinge/axle center geometry in Edit Mode; Shift+S > Cursor to Selected. Return to Object Mode; Set Origin > Origin to 3D Cursor. Apply Scale with Ctrl+A; avoid applying Location to preserve intentional origins.

## Candidate FBX export preset
- Selected Objects only.
- Object types Empty and Mesh.
- Scale 1.00.
- Apply Scalings: FBX Units Scale.
- Forward: -Z Forward; Up: Y Up.
- Apply Transform enabled (experimental).
- Bake Animation disabled unless exporting animation.

## Unity validation
Inspect imported child transforms with Local gizmo orientation and Pivot mode. Verify hinge axis and single-axis rotation.

## Studio automation and review
- Linked selection only works for disconnected geometry; fused parts require segmentation or explicit modeling metadata.
- Compute hinge centers and axes from authored mechanical metadata; selection centroid is not always the true hinge center.
- Preserve relative transforms, attachment sockets, rest poses, unit scale and mechanical limits across export and import.
- Apply Transform is experimental and not a universal fix for axis conversion; validate against pinned Blender and Unity versions, hierarchy, nonuniform scale and importer axis settings. Do not apply this static mechanical preset blindly to armatures or animated assets.
- Generate regression fixtures with hinges, sliders and detachable components; compare expected pivot position, axis and motion after FBX import, including LODs.
- Preserve original Blender source and use export copies where needed.
- No production code, exporter settings or assets modified; no tests performed.
