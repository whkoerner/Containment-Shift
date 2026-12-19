# URP horror lighting and bodycam effects
Owner-supplied candidate visual research; untested.

## Tower atmosphere
No skybox, ambient color #06080A, fog #080B0E, exponential squared density .045–.06. Remove directional light in enclosed tower scenes. Amber point lights #FF8C24, intensity 1.5, range 6m near pipes and doors; angled shaft spotlights and dust/beam effects.

## Gameplay volume
Enable camera post-processing. Global Volume: ACES tonemapping, contrast +18, saturation -15, vignette intensity .35/smoothness .4, bloom threshold 1.1/intensity .4, Medium 1 film grain intensity .25.

## Bodycam volume
Separate profile: lens distortion -.38, scale .92, chromatic aberration .65, Large 02 film grain .75, cyan-green filter #D8FFE8, contrast +30. Proposed animated grain and camera jitter.
BodycamPostProcess.cs MonoBehaviour references normalGameplayVolume, bodycamVHSVolume, spectatorCamera and optional lowResBodycamRT (480x270 point filtered). Start calls SetBodycamFilterActive(false); method toggles normal volume enabled=!active and VHS volume enabled=active. Integrate with BodycamSpectator enter/exit. Render texture and jitter are not implemented in supplied script.

## Retro rendering option
640x360 point-filtered render texture assigned to gameplay camera and displayed fullscreen via RawImage. Optional 480x270 spectator feed. Preserve native-resolution UI.

## Review notes
- Treat settings as tunable art presets, not universal requirements. Verify actual URP version, volume override names and fog support; standard fog is not volumetric scattering. Integrate earlier flashlight cone and dust effects.
- Use camera-specific volume masks or local profile blending; avoid global toggles affecting other cameras. Restore state on revive, scene transition and disconnect.
- Provide brightness calibration, reduced grain/distortion/flicker and motion accessibility options. Maintain readable silhouettes, interaction prompts and navigation in darkness.
- Benchmark shadowed lights, transparent beams, post-processing and render texture compositing on target hardware. Lower resolution may reduce pixel cost but does not guarantee large overall performance gains.
- Validate aspect ratio, point sampling, UI scaling, camera output and render texture lifecycle. Preserve existing URP configuration and Studio preview lighting.
- Candidate regression scenes: dark corridor, vertical shaft, four flashlights, emergency blackout and bodycam transition. No production changes or tests; supplied script preserved in condensed form.
