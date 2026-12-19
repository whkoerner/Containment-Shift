# Gameplay glue, polish and production readiness
Owner-supplied candidate requirements; condensed and untested.

## UX
- Escape pause/calibration: mouse sensitivity, master/voice volume, mic gain; persist settings including FOV and fullscreen via PlayerPrefs. Local pause must suppress input without pausing multiplayer simulation.
- Unstuck/elevator recovery proposed 10s cooldown. Server validate genuine stuck condition and safe destination; prevent free escape, quota or combat exploits.
- Engineer clipboard in hub: match 10/14/18mm sockets; drill fast/loud versus wrench slow/quiet; early sealing saves Pure Flux; silence near blind hounds.
- Wrist scanner/audio ping or stairwell floor status boards identify urgent pipe pressure by deck (FLOOR -03: CRITICAL PRESSURE).

## Game feel
- Orange sparks, metallic ratchet pitch ramp and .03s micro-shake on socket lock or wrench impact. Local presentation only; avoid global time-scale hit-stop, use additive camera effects and reduced-motion options.
- Readable 1–2s preattack tells; Hound inhale before charge, Dropper slime/grate rattle 1.5s before drop. Validate counterplay and accessibility cues.
- Tension audio drone when monster within 15m or pipe above 80% pressure; fade/silence after danger. Avoid omniscient threat disclosure; use perceptible threats and hysteresis.

## Production
- Handle host disconnect via NGO callbacks, clean session/voice shutdown and return to menu with Host Disconnected notice. This is recovery, not host migration; actual migration requires state transfer and transport/session support.
- Pool sparks and cosmetic rubble; networked sockets require compatible NGO prefab pooling and authoritative ownership/reset. Benchmark rather than promise zero GC or stutter.
- Persist settings with validation/defaults; versioned atomic cosmetic saves and backup recovery. Microphone calibration and capture consent remain separate.

## Proposed build order
1. Greybox gym: one Flux pipe, drill, wrench, three loose sockets, special crate, Acoustic Juggernaut. Tune 60-second repair loop, colliders, sound and counterplay.
2. Connect hub and tower; validate full three-shift co-op cycle and five-floor solo descent.
3. Add calibration and clipboard, then observe 2–3 uncoached testers and refine onboarding.

## Integration
Reuse existing Annex session controls, procedural traversal, grab and coolant prototypes; verify live repository before implementation. Move pause/disconnect safety earlier if needed for reliable tests. Record build SHA, expected/actual outcomes, logs and performance. No production code, scenes or assets changed; no tests performed.
