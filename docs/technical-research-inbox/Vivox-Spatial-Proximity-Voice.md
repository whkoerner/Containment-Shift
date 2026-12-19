# Vivox spatial proximity voice
Owner-supplied candidate research; condensed, uncompiled and untested.

## Setup
Evaluate com.unity.services.vivox with existing Unity Authentication and Multiplayer Sessions. Link cloud project, configure Vivox service and credentials according to pinned SDK documentation.

## ProximityVoiceManager.cs
Persistent MonoBehaviour singleton, DontDestroyOnLoad. maxAudibleDistance=35m, fullVolumeDistance=3m, fadeIntensity=1.2. InitializeVivoxAsync awaits VivoxService.Instance.InitializeAsync and LoginAsync after Unity Services authentication. JoinProximityChannel uses TowerVoice_{lobbyJoinCode}, Channel3DProperties with audible/conversational distances, fade intensity and InverseByDistance model; JoinPositionalChannelAsync with AudioOnly. Tracks activeChannelName and isConnectedToVoice. LeaveProximityChannel awaits LeaveChannelAsync then clears state.

## PlayerVoiceTracker.cs
NGO NetworkBehaviour; owner-only position updates every .25s (4Hz). Uses playerCameraTransform or root fallback; Set3DPosition supplies speaker/listener positions and listener forward/up orientation to active channel.

## Optional effects
- Non-positional spectator radio channel with low-pass/static presentation.
- Local occlusion approximation via Physics.Linecast and participant local volume (-15 proposed).
- Integrate microphone loudness events with VoiceMonsterAlert and authoritative entity hearing.

## Review notes
- Verify pinned Vivox API signatures, platform support, pricing, permissions and cloud configuration. No services configured.
- Distance attenuation does not itself simulate walls. Validate occlusion controls, volume units, smoothing and restoration; avoid overriding user volume preferences.
- Use authenticated session-scoped channel authorization, not a public join code as a security boundary. Avoid logging channel identifiers. Handle initialization, concurrent joins, failures, disconnect, logout and session transitions.
- Require informed microphone opt-in, mute, device selection and clear active indicators. Do not assume simultaneous Unity Microphone and Vivox capture works reliably; evaluate supported capture/loudness hooks and shared device lifecycle. Voice mimic recording requires separate explicit consent.
- Reconcile spectator radio proposal with earlier anti-callout rules; default to existing restrictions until approved. Separate corpse speaker position from spectator listener position and prevent remote information leakage.
- Use unscaled update timing where appropriate; track correct local avatar, camera and ragdoll mounts. Keep solo mode offline without mandatory cloud voice.
- Test spatial attenuation across floors, occlusion, mute, reconnect, death/revival, device conflicts and remote multiplayer. Full scripts not archived verbatim; interfaces, parameters and behavior preserved. No production changes or tests.
