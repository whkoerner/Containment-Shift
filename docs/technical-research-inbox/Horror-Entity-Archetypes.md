# Horror entity behavioral archetypes

Owner-supplied design research. Candidate mechanics, not approved roster or tested implementations.

| Entity type | Core mechanic | Candidate Unity implementation |
|---|---|---|
| Gaze-Locked (Weeping Angel) | Freezes when inside the player's camera frustum; sprints silently when the player blinks or turns away. | GeometryUtility.TestPlanesAABB() plus Physics.Linecast occlusion check; toggle NavMeshAgent speed between zero and maximum. |
| Mimic / Doppelgänger | Disguises itself as a harmless prop (chest, chair, mannequin) or mimics a teammate's voice/appearance until approached. | Swap mesh/collider states via proximity trigger or shared shader dissolve revealing teeth/limbs on interaction. |
| Light-Sensitive / Shadow Lurker | Retreats or burns away in bright flashlight beams, forcing battery management in dark corridors. | Vector3.Angle cone check plus Physics.Raycast from flashlight SpotLight; reduce aggression or enter flee state. |
| Sound-Hunter (Blind Stalker) | Cannot see players; pursues footsteps, dropped items or microphone input. | Broadcast OnSoundEmitted(Vector3 pos, float radius) on sprint or object throw; update NavMeshAgent.SetDestination(). |
| Perception / Sanity Hallucination | Player-specific peripheral flickers and whispers; vanishes without physical damage. | Temporary camera-relative prefabs outside forward FOV, removed when directly observed. |
| Environmental Haunt | Named as an additional archetype in the submission; detailed mechanics not supplied. | Pending design. |

## Owner-supplied design principles
- Imperfect senses: investigate last known seen/heard position, search nearby, then give up rather than knowing player.position omnisciently.
- Audio before visuals: distant scraping, breathing and footsteps through walls establish dread before the creature appears.
- Dynamic retreat routes: flee into vents, floor shadows or around corners rather than simply despawning when stunned or flashed.
- Vary tempo: combine slow relentless pursuers with fast erratic ambushers such as the ceiling spider-cat to require different tactics.

## Technical review notes (not tested)
- Frustum intersection alone is not proof of visibility; use occlusion, multiple sample points, appropriate tolerances and multiplayer observer rules.
- Use explicit blink gameplay state if needed; avoid assuming camera visibility implies actual gaze.
- Light sensitivity should consider beam range, intensity, occlusion and hysteresis.
- Sound perception should use structured gameplay noise events, attenuation and acoustic connectivity. Microphone features require opt-in and appropriate privacy controls; teammate voice mimicry requires consent.
- Hallucinations should be local presentation effects, separate from authoritative damage and collision.
- Use shared perception, memory, navigation and state-machine modules; avoid duplicating entity-specific systems. Validate against current game architecture and Creative Bible.
- Distinguish candidate archetypes from approved entity roster; no implementation or tests performed.
