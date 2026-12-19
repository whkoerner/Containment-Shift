# Playground benchmark — LOCAL laptop, Unity dev build pg-2026-12-18.4 (base 2dd4eac)
Label: **local hardware, unattended automated run, Studio-triggered** (not human-verified, not a release build).
Hardware: RTX 5070 Ti Laptop 12 GB, Core Ultra 9 275HX, 32 GB, Windows 11, 1280x720 windowed. Asset CS-0003-run3 (LOD0 25k tris, LOD1 12k, LOD2 5k, LOD3 1.5k), walk clip, staggered phases.
Method: grid spawn, 1.5 s warm-up + 3 s measure per cell; counts 1..800; 96 cells. **Frame rate is capped at 240 fps (display/vsync), so 4.17 ms means "at cap", not a true cost.**
Raw: bench.csv / bench.json.

## Findings (measured)
- Bottleneck is the GPU, not CPU/animation/physics: CPU ms ≈ GPU ms (CPU waits on GPU) at every loaded cell.
- Animation cost is negligible: 800 x LOD0 = 162.0 ms animated vs 160.9 ms static; 800 x LOD3 = 14.3 vs 13.6 ms.
- Collision on/off (42.7 vs 44.2 ms at 800) and offscreen-animation on/off (43.1 ms): no meaningful effect.
- Triangles matter: forced LOD0..3 at 800 = 162 / 76.8 / 36.2 / 14.3 ms (20M / 9.6M / 4.0M / 1.2M tris).
- Shadows are the largest single lever with auto LOD: 800 instances 44.2 ms -> 11.9 ms with shadows off; 400: 23.8 -> 6.8 ms. Dark lighting also cuts it (13.1 ms at 800).
- Auto LOD (6/14/30 m) at 800: 44.2 ms, 4.74M tris — keeps too many instances on LOD1/LOD2 for a 720p view; thresholds should be screen-size based.
- Quality levels at 400 instances (auto LOD): Very Low 12.8, Low 14.3, Medium 16.9, High 21.3, Ultra 23.8 ms.
- Matches user's earlier stress test: 21M tris LOD0 = 5-9 fps.
