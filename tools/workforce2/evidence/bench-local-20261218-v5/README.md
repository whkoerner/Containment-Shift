# Playground benchmark v5 — LOCAL laptop, Unity dev build pg-2026-12-18.5 (screen-size LOD + no shadows on LOD2+)
Same method/hardware as ../bench-local-20261218 (v4). Unattended, Studio-triggered; not human-verified.
Auto LOD, shadows on, animation on (frame ms; lower is better):
| instances | v4 | v5 |
|---|---|---|
| 100 | 6.73 | 6.62 |
| 400 | 23.83 | 19.26 |
| 800 | 44.20 | 28.93 |
Auto-LOD 800 with shadows off: 12.91 ms, so remaining shadow cost is ~16 ms (LOD0/1 casters + cascades). No instances reached LOD3 in this grid.
Unchanged findings: animation cost negligible, collision/offscreen-anim no effect, GPU-bound.
Next levers: shadow distance/resolution in graphics presets, tune screen thresholds.
