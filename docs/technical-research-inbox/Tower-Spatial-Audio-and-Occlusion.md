# Tower spatial audio and occlusion
Owner-supplied candidate research; condensed, uncompiled and untested.

## Mixer routing
FacilityAudioMixer: Master > SFX_Spatial > Pipe_Hazards; separate Player_Foley and Radio_Comms groups. Spatial footsteps, sockets and entities; pipe hiss, rattles and explosions; dry first-person breathing, drill and flashlight; radio lowpass 1800Hz/highpass 400Hz. Proposed sidechain ducking of ambient sounds during rupture via Send and Duck Volume.

## Shaft acoustics
AudioReverbZone at shaft centers, Hangar or SewerPipe preset, min distance 4m, max 14m. Spatial sources reverb mix 1, local drill 0. Pipe hiss looping 3D source, logarithmic/custom rolloff, min distance 1.5m, max 22m. Pressure ratio netPressure/100 drives volume lerp(.15,1) and pitch lerp(.85,1.65) while intact.

## AudioWallOcclusion.cs
MonoBehaviour requiring AudioSource and AudioLowPassFilter. wallAndFloorLayer mask, muffled cutoff 650Hz, clear cutoff 22000Hz, check interval .15s. Awake caches filter and initializes target cutoff. Update resolves Camera.main, interpolates cutoff toward target at rate 10*deltaTime; periodically Physics.Linecast from source to camera, sets target according to obstruction. Intended for monsters, pipes and dropped sockets; opening doors or moving into shafts restores clarity.

## Review notes
- Reverb zones respond to listener location; overlapping shaft zones and vertical leakage require testing. Standard zones do not model acoustic propagation through geometry.
- Route hazard send and ducked ambience through separate branches to avoid self-ducking or feedback; verify mixer effect order and gain staging.
- Use actual active local AudioListener (including bodycam transitions), not permanently cached Camera.main. Handle scene changes, pooling, pause and listener switching.
- Linecasts cost CPU; stagger checks, prioritize audible sources, use distance culling and profile many simultaneous emitters. Exclude self colliders and triggers; account for grates, doors and multiple paths. Single-ray occlusion is approximate.
- Clamp pressure ratio and restore/stop hiss on rupture, repair and late join. Keep audible presentation separate from authoritative monster hearing events.
- Provide volume controls, comfortable peak levels and reduced ringing options. Verify radio processing compatibility with Vivox rather than assuming Unity mixer routing.
- Candidate Studio metadata: audio anchors, surface materials, shaft reverb markers and acoustic portal/door metadata.
- Test vertical localization, closed/open bulkheads, pressure cues, simultaneous ruptures and spectator transitions. No production changes or tests; script preserved in condensed form.
