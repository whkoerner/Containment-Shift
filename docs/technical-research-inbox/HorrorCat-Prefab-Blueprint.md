# Horror cat prefab blueprint
Owner-supplied reference; untested, not production configuration.

## Physics layers
Suggested slots: 6 Monster (root and all descendants; exclude from creature raycasts); 7 WalkableFloor (rooms, stairs, NavMesh floors); 8 CrawlableSurface (walls, ceilings, vent interiors); 9 Obstacle (solid walls, closed doors, pillars). Crawlable mask includes WalkableFloor and CrawlableSurface. Floor mask WalkableFloor; spider ground mask both walkable and crawlable; AI obstacle mask Obstacle.

## Hierarchy
```text
HorrorCat_Root [Monster]
  Components: NavMeshAgent, Animator, RigBuilder, AudioSource x2
  Scripts: CuteToHorrorCatController, HorrorCatAI, ProceduralSpiderWalk,
           SurfaceSpiderCrawler, VentCeilingAmbush, HorrorCatJumpscare, HorrorCatAudio
  VisualBody_Offset
    Cat_Mesh_And_Armature (FBX)
      SkinnedMeshRenderer (MonsterForm blendshape, wet vein material)
      Armature
        Hips -> Spine -> Chest -> Neck -> Head
          LeftEye_Bone
          RightEye_Bone
          Jaw_Bone
          FaceAnchor (in front of snout/eyes)
          JumpscareLight (disabled)
  Rig_1
    FL_LegIK (TwoBoneIKConstraint) -> Target_FL, Hint_FL
    FR_LegIK (TwoBoneIKConstraint) -> Target_FR, Hint_FR
    BL_LegIK (TwoBoneIKConstraint) -> Target_BL, Hint_BL
    BR_LegIK (TwoBoneIKConstraint) -> Target_BR, Hint_BR
    HeadAim (MultiAimConstraint, source PlayerCamera)
    JawOverride (OverrideTransform, constrained Jaw_Bone)
  SpiderSensors
    HomeSensor_FL (wide forward-left)
    HomeSensor_FR (wide forward-right)
    HomeSensor_BL (wide back-left)
    HomeSensor_BR (wide back-right)
```

## Inspector reference map
| Component | References |
|---|---|
| CuteToHorrorCatController | Cat skinned renderer and body material; Rig_1, JawOverride, HeadAim; spine, neck, upper/lower leg bones; left/right eye bones; Main Camera target |
| ProceduralSpiderWalk | Pair Target_FL/FR/BL/BR with corresponding HomeSensor; WalkableFloor + CrawlableSurface; VisualBody_Offset, not root |
| SurfaceSpiderCrawler | Main Camera target; ProceduralSpiderWalk; WalkableFloor + CrawlableSurface |
| HorrorCatAI | Main Camera; transformation controller and spider walk on root; Obstacle mask |
| VentCeilingAmbush | Ceiling hide spot rotated X=180 degrees; grate Rigidbody; WalkableFloor mask |
| HorrorCatJumpscare | Main Camera; FaceAnchor; disable list containing FPS controller, HorrorCatAI, SurfaceSpiderCrawler; JumpscareLight on head |

## Initial states
Enable transformation controller, audio, Animator, NavMeshAgent and HorrorCatAI for ordinary spawn; use VentCeilingAmbush instead of AI for vent spawn. Disable ProceduralSpiderWalk and SurfaceSpiderCrawler initially. Suggested camera near clip 0.05m.

## Review notes (not tested)
- Inspect existing TagManager and collision matrix; do not overwrite occupied layer indices. Unity objects have one layer, so walls that are both crawlable and occluding must be included in both relevant masks or use carefully configured separate colliders. Layers alone do not configure the collision matrix.
- Use explicit mutually exclusive movement states and initialization order; vent spawn must not briefly activate floor navigation. Preserve Animator/RigBuilder evaluation when procedural IK is active.
- Validate rig hierarchy, avatar, targets/hints, rest offsets, material ownership, and sensor coordinate spaces. Root logic owns gameplay movement; visual offset must not feed back into sensors.
- Bind actual local player camera through gameplay contracts, not Camera.main assumptions in multiplayer. Camera near clip is a candidate, not a guarantee against clipping; test framing and depth precision.
- Test prefab wiring automatically, missing references, spawn variants, all movement transitions, collision masks, cancellation and multiple creatures.
