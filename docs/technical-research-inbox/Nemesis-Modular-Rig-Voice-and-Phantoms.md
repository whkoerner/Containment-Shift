# Nemesis modular rig, voice transport and phantoms
Owner-supplied candidate research; condensed, uncompiled and untested. Companion to Adaptive-Nemesis-and-Fear-Profiling.md.

## Blender rig
Base humanoid engineer creature target ~4,000 triangles, T/A pose. Separate Mutation_ExtraLimbs (two arms), Mutation_ClusterEyes (4–6 eyes), Mutation_VocalSac (Basis/Inflate shape keys), Mutation_ShadowSpines. Shared armature with Arm_Extra_L, Arm_Extra_R, Jaw_Sac branching from upper spine/head. Automatic weights as starting point; export FBX with leaf bones disabled, validate transform settings and blendshape import. Toggle individual skinned renderers via replicated mutation descriptor.

## NetworkScreamMimic.cs
Proposed persistent NGO manager with server compressed bank and client playback pool, each capped at ten clips. Named custom message StolenScreamPacket; register/unregister on network spawn/despawn. Proposed mono 16kHz to 8kHz downsampling and signed 8-bit PCM quantization; two seconds ~16KB payload. ReliableFragmentedSequenced transport, length-prefixed samples, server forwarding, reconstruction into 8kHz AudioClip, random playback selection.
Do not implement silent recording: explicit separate opt-in for capture and sharing/replay, session-local retention, deletion and synthetic fallback. Prefer server-selected clip IDs and targeted playback events rather than broadcasting all raw clips. Validate sender, length before allocation, remaining bytes, rate limits and aggregate memory/bandwidth; separate upload and playback channels, accept playback only from server, avoid host self-forward recursion. Verify transport limits; fragmentation does not guarantee delivery under all conditions. Resample using actual frequency/channel count and anti-alias filtering; dispose evicted clips, clear on disconnect/consent withdrawal. Existing one-second buffer cannot supply two seconds. No raw audio collected here.

## PhantomHallucinationSpawner.cs
Owner-only local non-networked phantom, gated by director hallucination trait. Interval 25–55s, distance 6.5m, behind/side angle ±110–165 degrees, wall linecast, lifetime 6s. Camera angle below 22 degrees triggers dissolve after .25s, optional smoke prefab. Proposed whisper and flashlight-triggered dissolve not implemented.
Use active local camera, ground and clearance checks, safe-zone/death/spectator exclusions, actual visibility and flashlight state if required. Guard pending dissolve once, cancel callbacks on despawn, clean particles and phantom. Avoid repeated Invoke calls and stale timers. Provide reduced scare settings and bounded pacing.

## Integration and validation
Reuse existing director, rig, audio and local hallucination contracts; do not introduce competing managers. Test FBX bone weights and shape keys, mutation LODs, host/dedicated server/remote clients, malformed packets, consent disabled, clip cleanup, phantom placement and scene transitions. No production changes or tests; supplied scripts preserved in condensed form.
