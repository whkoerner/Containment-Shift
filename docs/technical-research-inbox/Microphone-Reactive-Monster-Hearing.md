# Microphone-reactive monster hearing
Owner-supplied candidate research; condensed, uncompiled and untested.

## VoiceMonsterAlert.cs
NGO NetworkBehaviour on player prefab. Owner captures default microphone into looping one-second AudioClip at 16kHz without playback. Sample window 128; compute RMS sqrt(sum(sample²)/count), multiply by micGain=1.5. Whisper threshold .02, scream threshold .15. Ignore below threshold; broadcast every .35s at most. Interpolate hearing radius from 8m to 26m using InverseLerp between thresholds; priority 2 for scream, otherwise 1. BroadcastVoiceNoiseServerRpc(position,radius,priority) invokes SoundEmitter.EmitSound. OnNetworkDespawn ends microphone capture. Expose currentMicLoudness for HUD.
## Settings and gameplay
Candidate gain slider .5–4, live calibration meter, device selection, platform microphone permission description. Optional open-mic gameplay and push-to-talk integration. Supports local solo host concept and co-op; evaluate shared capture with existing voice chat/mimic systems.
## Review notes
- RMS is normalized amplitude, not calibrated acoustic decibels; thresholds need device calibration, noise gate, smoothing and hysteresis.
- Require explicit informed microphone opt-in, visible active indicator, mute/disable controls and no-mic alternative. Distinguish gameplay detection from voice chat and voice recording. Send only bounded loudness metadata, not raw audio; no persistent recording needed.
- Server derives source position from authoritative player state, validates sender, alive status, mode, rate and finite bounded loudness; computes radius and priority itself. Do not trust client-provided position/radius. Client microphone amplitude cannot be independently authenticated.
- Reuse sample buffers, handle circular wrap and actual channel/sample rate, permission denial, device disconnect, capture startup failure and cleanup on disable/session exit. Verify platform permissions and offline behavior.
- Integrate one shared microphone capture service with proximity voice and optional consent-based mimic feature; avoid competing Microphone.Start calls. Respect spectator restrictions and safe-room/pause phases.
- Route events through existing authoritative sound bus and entity hearing; apply occlusion and priority policy. Test quiet speech, background noise, screaming, no microphone, mute, solo, remote client, disconnect and performance.
- Full script not archived verbatim; interfaces, algorithms and parameters preserved. No production changes or tests.
