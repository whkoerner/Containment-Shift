# CS-R0001 Biological Containment Laboratory - modular kit (sandbox evidence)

Evidence type: **sandbox Blender 5.3.1 generation + numpy/scipy geometry checks. Not Unity, not hardware, no human review.**
Reproduce: `blender -b --factory-startup -P blender/room_kit.py -- kit_dir`, `blender -b --factory-startup -P blender/room_assemble.py -- lab_dir render=0`,
`python blender/room_qa.py kit_dir lab_dir out.json` (render=1 adds Cycles normal/emergency/dark previews, 20 samples so they are noisy).

Delivered: 24 separate kit pieces (floor, drain floor, damaged floor, wall, door wall, window wall, broken window, corner post, ceiling, duct, 3 pipes, valve with separate handle,
emergency light with separate lens, warning sign, electrical cabinet with separate door/switch/indicator + damaged variant, research station, storage rack, containment chamber with separate glass/hatch/status light,
debris, security + maintenance doors with hinge pivots), LOD1/LOD2 on the 6 pieces with enough geometry, per-piece colliders/sockets/metadata (kit_manifest.json), five assembled 12 x 9 m variants
(operational, abandoned, breach, emergency_power, damaged) from the same kit.

Measured: see room_qa.json (per-piece pivot/footprint/seam/material/collider checks; per-variant capsule r=0.30 and two-abreast r=0.60 connectivity security->maintenance with doors open,
alternate routes with the south or north corridor blocked, closed doors block the route, equipment collider overlaps).

NOT verified / limitations: Unity import (axis, scale, pivots), the live ProcGen manifest fit and door widths, stair shell, navmesh, rendered/physics/network cost, texture-based PBR (materials are factor-only,
glass transparency does not render in Cycles preview), no fallen-rack/flooded variants, hand-authored low-poly boxes (no wear/dirt detail yet), LODs by decimation only.
