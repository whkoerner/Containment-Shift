# Mechanical tool parts and detachment
Owner-supplied research; uncompiled and untested.

## Asset preparation
- Separate main body, moving triggers/levers/gears and detachable batteries, magazines or heads into distinct objects.
- Place origins precisely on hinge pins, axles or sliding axes. Export together as FBX preserving relative transforms.
- Use empty parent transforms as mechanical pivots; animate local rotation/position through Animator clips or code. Prefer a reusable prefab wrapper over unnecessarily unpacking imported model instances.
- Create detached physics prefab with matching geometry, Rigidbody and simple box/capsule collider.

## ToolPartDisconnect.cs
```csharp
using UnityEngine;

public class ToolPartDisconnect : MonoBehaviour
{
    public GameObject attachedPartMesh;
    public GameObject detachedPartPrefab;

    public void DisconnectPart()
    {
        attachedPartMesh.SetActive(false);
        GameObject droppedPart = Instantiate(
            detachedPartPrefab,
            attachedPartMesh.transform.position,
            attachedPartMesh.transform.rotation
        );
        Rigidbody rb = droppedPart.GetComponent<Rigidbody>();
        if (rb != null)
        {
            rb.AddForce(attachedPartMesh.transform.up * 2f, ForceMode.Impulse);
        }
    }
}
```

## Reattachment
Remove or disable the physical world object when accepted into the tool; enable attached visual. Avoid independently simulated dynamic rigidbodies on attached components.

## Candidate Asset Studio capabilities
Generate mechanical part metadata, stable IDs, hinge/slider axes, limits, attachment sockets, detached prefab variants, collision proxies and animation-ready hierarchies. Validate Blender-to-Unity axes, scale, pivots, rest poses and LOD consistency. Candidate hierarchy: Tool_Root > Body, Lever_Pivot > Lever_Mesh, AttachmentSocket > DetachablePart_Attached. This hierarchy is a suggested reconstruction; the referenced SVG/diagram was not supplied.

## Review notes
- Guard null references and repeated detachment. Preserve world scale, inherited velocity and pose where appropriate.
- Server owns gameplay-relevant detachable items and inventory transactions; use existing network spawn/grab contracts. Cosmetic debris may remain local. Replicate attached state for late joiners.
- Reattachment must validate compatible part, ownership, proximity and slot availability; preserve battery charge or other item state. Avoid duplication and item loss.
- Attached rigidbodies are not universally forbidden; kinematic bodies or deliberate joint setups may be appropriate. Choose according to interaction requirements.
- Test hinge/slider limits, detach/reattach, repeated cycles, animation conflicts, collisions and multiplayer.
- Source logic preserved with inline comments condensed. No production changes or tests.
