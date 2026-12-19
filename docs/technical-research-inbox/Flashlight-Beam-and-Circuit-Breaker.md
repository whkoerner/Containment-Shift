# Flashlight beam and sector circuit breaker
Owner-supplied experimental reference; condensed, uncompiled and untested.

## VolumetricFlashlightCone.shader
URP unlit transparent cone mesh, local Z+ forward, UV.y from lens 0 to tip 1. Blend SrcAlpha One, ZWrite Off, Cull Back. Core.hlsl; vertex transforms position and normal to world space and position to clip space.
Properties: _BeamColor=(.85,.93,1,.22), _FresnelPower=2.8 (1–6), _DistanceFade=1.6 (.5–5), _NearFadeDist=1.1 (.2–3), _DustNoiseTex white default, _DustSpeed=.12.
Fragment logic:
```hlsl
float3 viewDir = normalize(GetWorldSpaceViewDir(IN.worldPos));
float3 normal = normalize(IN.worldNormal);
float fresnel = pow(saturate(abs(dot(normal, viewDir))), _FresnelPower);
float lengthFade = pow(saturate(1.0 - IN.uv.y), _DistanceFade);
float camDist = length(GetCameraPositionWS() - IN.worldPos);
float nearFade = saturate(camDist / _NearFadeDist);
float2 dustUV = IN.uv * _DustNoiseTex_ST.xy + float2(_Time.y * _DustSpeed, _Time.y * _DustSpeed * 0.5);
float dust = lerp(0.75, 1.25, SAMPLE_TEXTURE2D(_DustNoiseTex, sampler_DustNoiseTex, dustUV).r);
float alpha = _BeamColor.a * fresnel * lengthFade * nearFade * dust;
return half4(_BeamColor.rgb, alpha);
```
Toggle cone MeshRenderer alongside flashlightBeam in PlayerToolController, including battery depletion.

## FacilityCircuitBreaker.cs
NGO NetworkBehaviour with List<HorrorLightFlicker> sectorLights, List<Light> staticEmergencyLights, List<NetworkBulkheadDoor> poweredDoors. breakerLeverMesh; onEulerAngles=(-35,0,0), trippedEulerAngles=(35,0,0); breakerAudio, powerDownBoomClip, powerRestoreHumClip. NetworkVariable<bool> isPowerOn=true.
- OnNetworkSpawn subscribes to power changes and applies initial state.
- SetPowerStateServerRpc(bool turnOn), RequireOwnership=false, skips unchanged state, updates power, broadcasts audio; on outage closes powered doors via SetDoorOpenServerRpc(false).
- ApplyPowerState rotates lever, toggles flicker components and their Light components, toggles static emergency lights.
- PlayPowerAudioClientRpc selects restore hum or power-down boom.
- Intended player E reset and monster sabotage.

## Owner integration
- AI Director TensionPeak may trip sector breaker before vent ambush.
- HUD prompt for unpowered breaker: "[E] Reset Circuit Breaker".
- FacilityRoomModule roomLights list for procedural sector assignment.
- Proposed pump dependencies and darkness-dependent entity aggression.

## Review notes (not tested)
- Fake beam is not volumetric scattering; test camera inside cone, near clipping, wall intersections, depth fade, beam length against obstacles, transparent sorting and four-player overdraw. Noise texture offset unused. Cull Back may hide beam from inside.
- Server validates breaker interaction sender, range, permissions and sabotage; unrestricted RPC is not safe. Use existing electrical, door and interaction contracts.
- Pump power and aggression effects are proposed, not implemented. Emergency lights may need independent backup supply. Door fail-open/fail-closed behavior must preserve escape and objective reachability; coordinate hydraulic auto-open and extraction locks.
- Use authoritative sector/device registry with stable procedural IDs; handle late join, destruction, repair, event unsubscribe and scene lifecycle. Preserve prior fixture state and avoid flicker controller conflicts.
- Test blackout/restoration, multiple sectors, procedural connectivity, battery depletion, multiplayer and URP performance. Full scripts not archived verbatim; shader fragment, interfaces, parameters and behavior preserved.
