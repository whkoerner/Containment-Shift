# Technical research inbox — 2026-12-19

Status: owner-supplied reference material, unverified. Not production code or approved dependencies. No implementation or tests performed. This is a condensed index of the conversation, not a verbatim archive of all earlier snippets.

## Studio architecture
Separate local Ollama development application for overnight research, implementation, compilation, testing and isolated Git commits. Prefer reasoning quality over speed on RTX 5070 Ti laptop (12 GB VRAM). One authoritative Obsidian vault with domain-specific knowledge and agent working memory; indexed retrieval, executable recipes, deterministic rules, schema validation, bounded repair, research provenance and human review. Search tools: Ollama web search, SearXNG, official docs, GitHub, browser retrieval. Verify costs and licenses.

## Fur
Shell texturing (8–32 shells as candidate), alpha hair cards, sculpted clumps and hybrid approaches. Regional grooming, coat textures, density/length masks, fur LODs, skinned animation. Investigate UnityFurURP, ShellFurURP, Blender Geometry Nodes. Avoid exporting dense offline hair geometry. Benchmark overdraw, shadows and shell amplification in Unity 6 URP.

## Biological horror
Gaunt anatomy, stretched limbs, sunken eyes, asymmetric jaw, ribs and tendons; bake fine detail into normal/AO maps. Wet smoothness, regional wetness, thickness/transmission approximations, pulsing veins, noise dissolve, reflective eyes. Bounded procedural jitter and low-light flashlight validation. URP custom transmission rather than assuming native SSS.

## Transformation
Blender Basis + MonsterForm shape keys with matching vertex order and UVs; FBX export with compatible modifier workflow. Normalized monsterAmount drives morph, wet skin, vein pulse, fur recession, eyes, bone stretching and animation. References: CatMonsterTransform.cs, CuteToHorrorCatController.cs. Candidate shader properties _TransformAmount, _FurLength, _VeinMaskMap, _PulseSpeed, _VeinHeight. Powered sine pulse is not a true double heartbeat. Validate shared material isolation, named blendshapes, bone axes, compounded scaling, rig evaluation, reversible eye behavior, collision and LODs.

## Animation Rigging
Damped Transform for delayed neck/tail; Twist Chain for torso contortion; Override Transform for jaw; Multi-Aim for head; Two Bone IK for legs. HorrorRigTwitch.cs reference uses bounded Perlin noise and transformation weights. Verify rest offsets, package APIs and evaluation order.

## Procedural locomotion
ProceduralSpiderWalk.cs reference: four legs FL/FR/BL/BR, diagonal pairs 0+3 and 1+2; home sensors, world-space foot planting, raycasts, velocity lead, sine swing arc, average foot height. Candidate defaults stepDistance .45, stepHeight .28, stepDuration .14, overshootFactor .55. Generalize gait groups, support arbitrary limbs, prevent both groups starting on same frame, handle failed raycasts, moving platforms, reach, turning, terrain normals and interruption. Body height code does not implement tilt.

## Audio
HorrorCatAudio.cs reference: purr and growl loops, transformation burst, randomized claw taps at foot landing, pitch 1.15 to .48, distortion 0 to .72. Foley: dry pasta/celery snaps, wet sponge, fingernails on ceramic. Use crossfades rather than abrupt clip replacement, surface-specific contact events, source pooling, occlusion, spatial audio, concurrency and separate gameplay noise events. Verify recording licenses.

## Stalker AI
HorrorCatAI.cs reference: NavMeshAgent states CuteWander, Stalking, Transforming, FrozenStare, Chasing. Innocent wander, approach when unseen, transform nearby, freeze/stare when watched, chase/lunge. Candidate ranges 14m stalk, 6.5m transform, 1.6m attack; speeds 1.4/3.2/6.8; vision angle 65 degrees as implemented. See companion verbatim code reference. Verify camera selection in multiplayer, FOV semantics, line-of-sight endpoint, NavMesh readiness and path reachability, attack cooldown, animation rig dependencies, and state transitions. Do not disable Animator blindly if Animation Rigging depends on it.

## Coordination
Preserve Claude/Sol/Astra active branches. Latest owner-reported Claude checkpoint PR #19 9ba197f draft; installed Studio restart, reproducible decimator dependency, Playground rebuild/visual inspection, CS-0009 bake misses and asset reprocessing remain priorities. These are reported status, not independently verified here.
