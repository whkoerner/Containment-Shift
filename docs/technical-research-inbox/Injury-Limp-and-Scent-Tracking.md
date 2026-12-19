# Injury locomotion and scent tracking
Owner-supplied fictional game research; condensed, uncompiled and untested.

## PlayerLimpAndBleed.cs
NGO NetworkBehaviour references LimbDismembermentSystem, CharacterController, playerCamera. limpSpeedMultiplier=.52, limpStepFrequency=4.2, limpRollAngle=7.5 degrees, limpVerticalDip=.16m; clientBloodDecalPrefab, floorMask, bloodDropInterval=.85s, limpAudioSource, draggingFootstepClip.
- Detect missing left/right leg; reset camera when neither missing. Read controller velocity; decrement bleed timer at 1.5x when moving above .2m/s, otherwise .4x. Drop splatter on expiry.
- Owner camera: advance step cycle by deltaTime*frequency, sine wave positive half drives dip and side-dependent roll; lerp height at 14 and roll at 12. Play dragging step at wave>.85 once per cycle, reset latch below zero. Restore camera height and roll at rate 8 when stationary/uninjured.
- Downward raycast from root+up*.5, distance 2.5m. Spawn local decal at hit point+normal*.015, randomized yaw and scale .75–1.35, destroy after 45s. Server registers scent at hit point with OwnerClientId.

## BloodTrailManager.cs
Static registry of BloodScentNode(position, timestamp, victimClientId). Register with Time.time, cap at 150 nodes by removing oldest. ScentFadeSeconds=40. TryGetFreshestScentNear(monsterPos,sniffRange,minTimestamp,out bestNode): iterate backwards, remove expired nodes, select newest timestamp above minimum within range.

## BloodTrackerEntity.cs
Server-authoritative NGO entity, NavMeshAgent, sniffRadius=9m, patrolSpeed=3, trackingSpeed=6.4, directSightRange=7.5m; creatureAudio and scentLockSnarlClip.
- Close sight checks static player camera registry, angle<55 degrees, distance<=7.5 and raycast clear; pursue at trackingSpeed*1.1.
- Otherwise query newest scent within radius and newer than last followed timestamp; play scent-lock audio once on entering tracking, set destination to node and update timestamp.
- If no new scent and remainingDistance<=1.2, clear tracking, allow scents from last 15s and wander. Random point within 12m, NavMesh.SamplePosition radius 12; patrol timer 2–4.5s.
- Intended low-profile bloodhound or mutated crawler with audible sniff/snarl cues.

## Owner integration
Bio-Gel Bandage stops new scent emission while existing trail remains for 40s; injured player may need alternate route. Flux exposure can tint cosmetic decals iridescent violet-cyan to help teammates locate wounded players in darkness.

## Review notes (not tested)
- limpSpeedMultiplier is declared but unused; apply authoritative injury modifiers through existing movement system. Separate bleeding, injury, downed and dead states; bandaging is proposed, not implemented.
- Use additive camera effect layer with cached pose, reduced-motion options and coordination with head bob, spectating and tremors. Frequency is radians/sec in supplied sine calculation, not steps/sec.
- Server owns scent generation; independent client decals may diverge. Use bounded replicated visual events if consistent trails matter; pool decals, avoid headless visual instantiation, support reduced-gore alternatives.
- Registry needs session cleanup, expiration independent of queries, per-victim quotas and stable node IDs. Newest nearby node is not necessarily sequential or reachable; use victim-specific trail memory, navigation connectivity and scent attenuation. Avoid tracking through sealed walls/floors.
- Use authoritative living-player registry rather than Camera.main/static camera lists; explicit occlusion masks, NavMesh readiness and bounded sensor/path updates. Wander timer currently only advances when WanderRandomly is called.
- Integrate existing injury, locomotion, medical, AI and flux systems; test bandage, regeneration, multiple victims, late join, disconnect, round reset and performance.
- Full scripts not archived verbatim; interfaces, algorithms, parameters and design preserved as condensed notes. No production changes or tests.
