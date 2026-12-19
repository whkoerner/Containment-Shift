# First-person roguelike — modular tools, detachable parts and run progression

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; not compiled or integrated. Related: [Casino Vehicle Rewards and Roguelike Architecture](Casino-Vehicle-Rewards-and-Roguelike-Architecture.md), [Vehicle Unlocks, Garage and First-Person Driving](Vehicle-Unlocks-Garage-and-First-Person-Driving.md), [Solo Containment Roguelike](Solo-Containment-Roguelike.md), [Mechanical Tool Parts and Detachment](Mechanical-Tool-Parts-and-Detachment.md), [Solo Perk Draft and Floor Transitions](Solo-Perk-Draft-and-Floor-Transitions.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33), P06-M02-T01/T04/T05.

## Original pasted research

To combine a first-person roguelike mode with your custom moving/disconnecting tools, isolate the run inside a dedicated scene that pulls unlocked ToolData assets from UnlockManager, equips them to a first-person hand socket, and converts temporary run progress into permanent casino coins and vehicle unlocks when the run ends.
Here is the complete, modular architecture connecting your custom tools, roguelike run loop, and meta-progression economy.

1. Tool Data & Moving/Disconnecting Parts (ToolData.cs & ToolController.cs)

This ties back to your very first question: your 3D tool prefab has a rigged armature for moving parts (triggers, spinning blades) and an empty Transform socket for disconnecting parts (detachable magazines, batteries, or projectiles).
ToolData.cs (ScriptableObject):

```csharp
using UnityEngine;

[CreateAssetMenu(fileName = "NewTool", menuName = "Roguelike/Tool Data")]
public class ToolData : ScriptableObject
{
    public string unlockID;              // Matches CasinoReward.unlockID & UnlockManager
    public string toolName;
    public bool unlockedByDefault = false;
    public GameObject firstPersonPrefab; // Rigged tool model with ToolController attached
    public float baseDamage = 25f;
    public float fireRate = 0.25f;
}
```

Use code with caution.
ToolController.cs (Attach to your 3D Tool Prefab):

```csharp
using UnityEngine;

public class ToolController : MonoBehaviour
{
    [Header("Moving & Disconnecting Parts")]
    public Animator toolAnimator;          // Drives rigged moving parts (triggers, gears)
    public Transform detachSocket;         // Where detachable parts sit on the tool
    public GameObject detachablePartPrefab;// E.g., Battery cell, clip, or launched blade

    private GameObject currentAttachedPart;
    private float nextUseTime;

    void Start() => AttachPart();

    public void UseTool(float damageMultiplier)
    {
        if (Time.time < nextUseTime) return;
        nextUseTime = Time.time + 0.25f;

        // 1. Trigger moving parts animation
        if (toolAnimator != null) toolAnimator.SetTrigger("Use");

        // 2. Raycast hit detection from center of first-person camera
        Ray ray = Camera.main.ViewportPointToRay(new Vector3(0.5f, 0.5f, 0f));
        if (Physics.Raycast(ray, out RaycastHit hit, 50f))
        {
            if (hit.collider.TryGetComponent(out IDamageable target))
                target.TakeDamage(25f * damageMultiplier);
        }
    }

    // Disconnects the part into the physical world (reload, overheat, or throw)
    public void DisconnectPart()
    {
        if (currentAttachedPart == null) return;

        currentAttachedPart.transform.SetParent(null);
        if (currentAttachedPart.TryGetComponent(out Rigidbody rb))
        {
            rb.isKinematic = false;
            rb.AddForce((transform.forward + Vector3.up) * 4f, ForceMode.Impulse);
        }
        Destroy(currentAttachedPart, 5f);
        currentAttachedPart = null;
    }

    public void AttachPart()
    {
        if (detachablePartPrefab == null || detachSocket == null) return;
        currentAttachedPart = Instantiate(detachablePartPrefab, detachSocket);
        if (currentAttachedPart.TryGetComponent(out Rigidbody rb)) rb.isKinematic = true;
    }
}

public interface IDamageable { void TakeDamage(float amount); }
```

Use code with caution.

2. First-Person Tool Equipper (PlayerToolHolder.cs)

Attach this to an empty HandSocket child object on your Player Camera. It reads UnlockManager so any tool won in your Casino or previous Roguelike runs is available to equip.

```csharp
using System.Collections.Generic;
using UnityEngine;

public class PlayerToolHolder : MonoBehaviour
{
    public List<ToolData> allTools;
    public float runDamageMultiplier = 1f; // Boosted by roguelike upgrades

    private List<ToolData> unlockedTools = new List<ToolData>();
    private ToolController activeTool;
    private int currentIndex = 0;

    void Start()
    {
        foreach (var tool in allTools)
        {
            if (tool.unlockedByDefault || UnlockManager.IsUnlocked(tool.unlockID))
                unlockedTools.Add(tool);
        }
        if (unlockedTools.Count > 0) EquipTool(0);
    }

    void Update()
    {
        if (activeTool == null) return;

        if (Input.GetMouseButton(0)) activeTool.UseTool(runDamageMultiplier);
        if (Input.GetKeyDown(KeyCode.R)) { activeTool.DisconnectPart(); activeTool.AttachPart(); }

        // Scroll wheel to swap unlocked tools
        if (Input.mouseScrollDelta.y != 0 && unlockedTools.Count > 1)
        {
            currentIndex = (currentIndex + 1) % unlockedTools.Count;
            EquipTool(currentIndex);
        }
    }

    public void EquipTool(int index)
    {
        if (activeTool != null) Destroy(activeTool.gameObject);
        GameObject obj = Instantiate(unlockedTools[index].firstPersonPrefab, transform);
        activeTool = obj.GetComponent<ToolController>();
    }
}
```

Use code with caution.

3. Roguelike Run & Wave/Room Manager (RoguelikeRunManager.cs)

Place this in a separate Roguelike_Scene. It spawns randomized room/wave prefabs, tracks temporary run currency, applies between-wave buffs, and bridges rewards back to your main hub.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;

public class RoguelikeRunManager : MonoBehaviour
{
    [Header("Room / Wave Setup")]
    public List<GameObject> roomPrefabs;     // Modular arena/room prefabs
    public Transform roomSpawnPoint;
    public PlayerToolHolder playerTools;
    public string hubSceneName = "CasinoHub";

    [Header("Meta-Progression Rewards")]
    public CasinoReward milestoneVehicleOrTool; // Special unlock if beating stage 5
    public int stageMilestone = 5;

    private GameObject currentRoom;
    private int currentStage = 0;
    private int temporaryRunScrap = 0;

    void Start() => LoadNextStage();

    public void LoadNextStage()
    {
        currentStage++;
        if (currentRoom != null) Destroy(currentRoom);

        // Pick a random room/wave layout
        GameObject chosenPrefab = roomPrefabs[Random.Range(0, roomPrefabs.Count)];
        currentRoom = Instantiate(chosenPrefab, roomSpawnPoint.position, Quaternion.identity);
    }

    // Call this when all enemies in the current room are defeated
    public void OnStageCleared(int scrapEarned)
    {
        temporaryRunScrap += scrapEarned;

        // Example roguelike buff: +15% tool damage per cleared room
        playerTools.runDamageMultiplier += 0.15f;

        if (currentStage == stageMilestone && milestoneVehicleOrTool != null)
            UnlockManager.UnlockItem(milestoneVehicleOrTool.unlockID);

        LoadNextStage();
    }

    // Call this when player dies or interacts with an "Extract" portal
    public void EndRunAndExtract()
    {
        // Convert temporary run scrap into permanent Casino Coins
        int permanentCoins = temporaryRunScrap * 2;
        PlayerEconomy.AddCoins(permanentCoins);

        // Return to the Casino & Garage Hub
        SceneManager.LoadScene(hubSceneName);
    }
}
```

Use code with caution.

How the Complete Game Loop Ties Together

1. Start in Hub: Player spawns in the hub with a starter tool and starter car.
2. Enter Roguelike Portal: Loads Roguelike_Scene. Player uses their rigged moving/disconnecting tools to clear randomized stages, stacking temporary damage/speed buffs and earning temporaryRunScrap.
3. Extract or Die: EndRunAndExtract() converts scrap into permanent PlayerEconomy coins (and unlocks milestone rewards via UnlockManager) before returning to the hub.
4. Spend & Drive: Player walks into the Casino to gamble their coins on the Prize Wheel, Slots, Roulette, or Blackjack to win rare VehicleData and ToolData unlocks—then walks to the GarageSpawner to drive their new car.
If

## Integration and review notes (separate from supplied source)

- Source ends with incomplete "If"; no continuation inferred. All four classes and the damage interface are preserved as research, not an adopted or tested implementation.
- Reuse the existing engineering tool, interaction, inventory, grab/lease, facility and NGO contracts. A roguelike should extend the engineering and extraction loop, not automatically replace it with enemy-clear arenas. Use the same domain rules for solo and cooperative endless runs. Preserve D-017: an all-in casino win is required before purchasing a vehicle. Starter vehicles, direct milestone vehicle unlocks, permanent reward transfer after death, and casino tool prizes are unapproved proposals, not overrides. Meta-progression remains a design choice; distinguish victory, extraction, death, abandonment and retry.
- ToolData: immutable stable definitions; actually consume baseDamage and fireRate rather than the hardcoded 25 and 0.25 values in ToolController. Separate use action type, operating range, compatible sockets, cooldown, resource cost, attachment state, repair/engineering effect and optional damage. Validate IDs and references. Bind tool ownership, loadout and run-specific modifiers to authoritative state rather than global mutable definitions.
- ToolController: use the authenticated player's input context and existing interaction targeting rather than Camera.main or unrestricted 50 m damage rays. Host validates sender, ownership, reach, obstruction, cooldown, charge and target compatibility; local animations are presentation only. Do not introduce a conflicting damage interface. The sample AttachPart permits repeated creation and reload creates a replacement without consuming resources; enforce one stable attached part per socket, validate inventory, make attach/detach atomic and revisioned, distinguish cosmetic discarded parts from persistent salvage, and avoid duplicate grants or orphaned physics objects. Handle tool swap, death, scene transition, disconnect and cleanup. Preserve actual mechanical pivots, socket transforms and authored animation clips. Avoid unrestricted repeated detach/spawn.
- PlayerToolHolder: use the existing Input System and inventory/equipment slots. Validate index, empty/null catalog, valid prefab and component before replacing a working tool. A local first-person viewmodel is not the authoritative world item. Use local-only camera/hand visuals and a separate world representation where needed. Ensure cooldown, charges, run upgrades and attachment state cannot reset by swapping tools; suppress input in pause/table/vehicle contexts. Respect scroll direction and refresh ownership after a valid purchase.
- Run manager: use the existing repeatable shift lifecycle and versioned manifest-first procedural generation, with separate run seed streams for facility selection, encounters and perk draws. Random prefab instantiation alone does not establish valid room connectivity, extraction, mission feasibility or cross-biome compatibility. Validate empty catalogs, room references, spawn and traversal, completion predicates and player relocation before removing the current stage. Coordinate transitions via existing scene/session adapters; solo isolation can be state-based. Clear transient bodies, hazards and subscriptions safely.
- Integrity: public OnStageCleared and EndRunAndExtract accept repeated calls, arbitrary scrap, or invalid progression; introduce stable run/stage IDs, explicit phases, host-validated objectives, bounded rewards, checked arithmetic and exactly-once settlement. Persist pending settlements and outcome before scene transition, reject stale callbacks, prevent repeated conversions on disconnect/reload, and distinguish session state from durable career records. No arbitrary client-selected upgrades, payout or vehicle entitlement. Tune perk growth and caps rather than unbounded damage escalation. Stage 5, +15% and 2x conversion are examples only.
- Studio contract: tool body and mechanical components, separate detachable parts, pivots, rig/Animator triggers, clips, hand grip/attachment/interaction sockets, first-person and world representations, collision, mass, material/LOD/UV quality, units and provenance. Use verified free commercially permitted assets or original production. Prototype with grayboxes before ordering finished art. No extra spending.
- Acceptance: engine-free tests for loadout eligibility, attachment leases and resource accounting, modifier isolation, deterministic run selection, duplicate/stale stage clears, distinct death/extraction/victory outcomes and exactly-once settlement; Unity compile, physical tool use, detach/attach, swap and cleanup; solo run reset and cooperative endless host/client acceptance, rejoin and safe scene changes. Test actual installed Studio asset import separately. No code, gameplay changes, purchases or test results claimed by this intake.
