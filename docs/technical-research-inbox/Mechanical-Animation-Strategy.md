# Mechanical animation strategy
Owner-supplied research; not compiled or tested.

## Selection rules
| Feature | Procedural C# | Keyframe animation |
|---|---|---|
| Continuous motion | Drills, gauges, analog triggers | Less convenient for dynamic speed and interruption |
| Complex sequences | Requires coordination and state tracking | Reloads, unfolding, recoil |
| Modular parts | Flexible attachment and detachment | Hierarchy changes may break bindings |
| Performance | Simple transform updates | Animator evaluation overhead; benchmark rather than assume |

Prefer a hybrid: authored clips for choreographed equip/reload/unfold actions; procedural child transforms for continuous rotation, sliders, gauges and analog controls.

## ToolPartMover.cs
```csharp
using UnityEngine;

public class ToolPartMover : MonoBehaviour
{
    public Transform spinningPart; // Drag your child part here in the Inspector
    public float spinSpeed = 360f; // Degrees per second
    public bool isActive = false;

    void Update()
    {
        if (isActive && spinningPart != null)
        {
            // Rotates cleanly around the local Z-axis you set up in Blender
            spinningPart.Rotate(0f, 0f, spinSpeed * Time.deltaTime, Space.Self);
        }
    }
}
```

## Candidate Asset Studio rules
Generate motion metadata (stable part ID, local axis, rest pose, limits, speed, motion type, attachment sockets). Classify parts as continuous, input-driven, choreographed or hybrid. Preserve mechanical hierarchy and pivots through FBX and LOD generation. Generate Unity-ready bindings and motion validation fixtures.

## Review notes
- Do not let Animator and procedural scripts write the same transform simultaneously; use separate pivot layers or explicit ownership.
- Local Z is an example, not a universal hinge axis; use validated metadata.
- Synchronize authoritative activation, speed and mechanical state; cosmetic rotation can be derived locally from timestamps. Physics-relevant movement needs appropriate physics update and collision handling.
- Performance depends on object count, animation complexity and update scheduling; benchmark both approaches.
- Test interrupted sequences, attachment swaps, frame-rate independence, multiplayer late join and LOD consistency.
- No production code or assets modified; no tests performed.
