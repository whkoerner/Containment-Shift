# Authored maps and dynamic routes
Owner-supplied candidate design research, not tested. Claims about Content Warning's internal map implementation are supplied as inspiration and have not been independently verified.

## Design alternative
Hand-authored core architecture, vertical drops, stairwells, landmarks and sightlines; randomized route blockers, extraction locations, entity and loot anchors. Candidate initial facilities: geothermal plant and subterranean laboratory. Author destructible floors, pits and critical flux infrastructure with known collapse paths. Pre-bake navigation where feasible; dynamically toggle obstacles and links.

## DynamicRouteBlocker.cs
```csharp
using UnityEngine;

public class DynamicRouteBlocker : MonoBehaviour
{
    public GameObject openFrame;
    public GameObject blockedWall;
    [Range(0f, 1f)] public float blockChance = 0.4f;

    void Start()
    {
        bool isBlocked = Random.value < blockChance;
        if (openFrame != null) openFrame.SetActive(!isBlocked);
        if (blockedWall != null) blockedWall.SetActive(isBlocked);
    }
}
```

## Integration and review
- Preserve existing procedural generation work and Minecraft-like combinatorial replayability goal. Treat authored maps with dynamic routes as an additional mode, early vertical-slice strategy, or reusable authored sectors within larger procedural facilities, not an approved replacement.
- Server chooses route states using independent versioned RNG or authoritative manifest; replicate persistent states for late join. Local Random.value in Start is not multiplayer-safe.
- Validate route combinations against mission solvability, flux connectivity, rescue routes and extraction accessibility; avoid independent blocker rolls that disconnect essential areas.
- Pre-baked NavMesh reduces runtime generation complexity but does not eliminate navigation failures. Validate carving, links, destroyed floors, changing collision and AI replanning.
- Candidate Studio metadata: authored sector IDs, alternate route states, destructible anchors, navigation links, pipe sockets and validated spawn anchors.
- Test representative authored and procedural layouts against development cost, replayability, traversal and destruction performance.
- No production changes or tests; supplied code logic preserved with comments condensed.
