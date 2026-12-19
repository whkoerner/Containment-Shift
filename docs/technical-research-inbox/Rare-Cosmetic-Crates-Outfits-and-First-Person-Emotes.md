# Rare world cosmetic crates, outfits and first-person emotes

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; not compiled or integrated. Related: [Persistent Cosmetics and Blueprints](Persistent-Cosmetics-and-Blueprints.md), [Unified JSON Save, Reactive HUD and Feedback](Unified-JSON-Save-Reactive-HUD-and-Feedback.md), [Casino Vehicle Rewards and Roguelike Architecture](Casino-Vehicle-Rewards-and-Roguelike-Architecture.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33). The two pasted approaches conflict on casino cosmetic eligibility; see intake notes.

## Original pasted research

To make outfits and emotes exclusive to rare world loot crates instead of the casino, use a CosmeticCrateSpawner that rolls a low spawn chance across map anchor points at scene load, paired with a duplicate-protected CosmeticLootCrate that pulls directly from your locked OutfitData and EmoteData pools.

1. Keep Outfits & Emotes Out of the Casino

Update CasinoReward.cs so the casino strictly awards Currency, Vehicle, and Tool:

```csharp
public enum RewardType { Currency, Vehicle, Tool }
```

Use code with caution.
Your OutfitData and EmoteData assets stay completely separate, unlocking only when the player finds and opens a crate in the world.

2. Rare World Crate Spawner (CosmeticCrateSpawner.cs)

Place empty Transform markers in hidden alleys, rooftops, or secret roguelike side-rooms across your map. When the scene loads, this script rolls a rare percentage chance to spawn a physical crate at one of those spots.

```csharp
using System.Collections.Generic;
using UnityEngine;

public class CosmeticCrateSpawner : MonoBehaviour
{
    [Header("Spawn Settings")]
    public GameObject cratePrefab;                 // Prefab with CosmeticLootCrate attached
    public List<Transform> hiddenSpawnLocations;   // Place 10-20 secret spots around the map
    
    [Range(0f, 100f)]
    public float spawnChancePercent = 8f;          // 8% chance per map load/run
    public int maxCratesPerLoad = 1;

    void Start()
    {
        if (cratePrefab == null || hiddenSpawnLocations.Count == 0) return;

        // Roll rare spawn check
        if (Random.Range(0f, 100f) > spawnChancePercent) return;

        List<Transform> availableSpots = new List<Transform>(hiddenSpawnLocations);
        for (int i = 0; i < maxCratesPerLoad && availableSpots.Count > 0; i++)
        {
            int idx = Random.Range(0, availableSpots.Count);
            Transform spot = availableSpots[idx];
            availableSpots.RemoveAt(idx);

            Instantiate(cratePrefab, spot.position, spot.rotation);
        }
    }
}
```

Use code with caution.

3. Duplicate-Protected Loot Crate (CosmeticLootCrate.cs)

Attach this to your 3D crate prefab (on the Interactable layer). When the player walks up and presses E, it filters out cosmetics they already own, unlocks a random locked outfit or emote, plays lid/VFX feedback, and awards bonus coins if the player already owns every cosmetic in the game.

```csharp
using System.Collections.Generic;
using UnityEngine;

public class CosmeticLootCrate : MonoBehaviour, IInteractable
{
    [Header("Cosmetic Pools")]
    public List<OutfitData> crateOutfits;
    public List<EmoteData> crateEmotes;
    public int duplicateFallbackCoins = 1000;

    [Header("3D Visuals & Audio")]
    public Transform crateLid;              // Hinged lid mesh (pivot at back edge)
    public GameObject beaconGlowEffect;     // Subtle particle/light aura so players spot it
    public AudioClip crateOpenSound;

    private bool isOpened = false;

    public string GetPromptText() => isOpened ? "" : "Press E to Open Rare Cosmetic Crate";

    public void Interact()
    {
        if (isOpened) return;
        isOpened = true;

        // 1. Gather all still-locked outfits and emotes
        List<(string id, string name, bool isOutfit)> lockedPool = new List<(string, string, bool)>();

        foreach (var outfit in crateOutfits)
        {
            if (!outfit.unlockedByDefault && !UnlockManager.IsUnlocked(outfit.unlockID))
                lockedPool.Add((outfit.unlockID, outfit.outfitName, true));
        }

        foreach (var emote in crateEmotes)
        {
            if (!emote.unlockedByDefault && !UnlockManager.IsUnlocked(emote.unlockID))
                lockedPool.Add((emote.unlockID, emote.emoteName, false));
        }

        // 2. Grant random locked cosmetic (or fallback coins if 100% collected)
        if (lockedPool.Count > 0)
        {
            var win = lockedPool[Random.Range(0, lockedPool.Count)];
            UnlockManager.UnlockItem(win.id);

            string category = win.isOutfit ? "OUTFIT" : "EMOTE";
            GameHUDManager.Instance?.ShowToast($"RARE CRATE {category}: {win.name.ToUpper()}!");
        }
        else
        {
            PlayerEconomy.AddCoins(duplicateFallbackCoins);
            GameHUDManager.Instance?.ShowToast($"ALL COSMETICS OWNED! +{duplicateFallbackCoins} COINS");
        }

        // 3. Visual & Audio Polish
        if (crateLid != null) crateLid.localRotation = Quaternion.Euler(-110f, 0f, 0f);
        if (beaconGlowEffect != null) beaconGlowEffect.SetActive(false);

        FeedbackManager.Instance?.PlaySFX(crateOpenSound, 0.03f);
        FeedbackManager.Instance?.SpawnVFX(FeedbackManager.Instance.confettiBurstPrefab, transform.position + Vector3.up, Quaternion.identity);
    }
}
```

Use code with caution.

Quick Map Design Tips for Rare Crates

• Audio/Visual Cue: Add a soft, looping chime AudioSource (3D spatial blend 1.0, max distance 12m) and a subtle light beam on cratePrefab so observant players exploring off the beaten path can hear or spot it without needing a minimap marker.
• Multi-Scene Support: Drop CosmeticCrateSpawner into both your Hub/Open World (with spawnChancePercent = 5f) and your Roguelike Room Prefabs (with spawnChancePercent = 12f) so players are rewarded for exploring side rooms mid-run.
Would

To add outfits and emotes to your first-person game so they plug straight into your Casino prize pool, Roguelike milestones, and SaveSystem, store equipped cosmetic IDs in GameSaveData, swap first-person arm meshes/materials for outfits, and temporarily pull the camera out to a third-person pivot when playing an emote.
Because your game is first-person, players won't see their own full body or dance animations unless you intentionally show them—here is how to make both feel rewarding in first person while keeping the exact same UnlockManager architecture.

1. Extend SaveSystem & CasinoReward

Add Outfit and Emote to your RewardType enum in CasinoReward.cs, and add two string fields to GameSaveData in SaveSystem.cs so equipped cosmetics persist across scenes:

```csharp
// In CasinoReward.cs
public enum RewardType { Currency, Vehicle, Tool, Outfit, Emote }

// In SaveSystem.cs -> GameSaveData
[Serializable]
public class GameSaveData
{
    public int coins = 500;
    public List<string> unlockedIDs = new List<string>();
    public string equippedOutfitID = "outfit_default";
    public string equippedEmoteID = "emote_wave";
}
```

Use code with caution.

2. First-Person Outfits (OutfitData.cs & PlayerOutfitManager.cs)

In a first-person game, the player sees their hands/sleeves during normal gameplay, and their full body in mirrors, vehicle seats (if third-person driving), or during emotes.
OutfitData.cs (ScriptableObject):

```csharp
using UnityEngine;

[CreateAssetMenu(fileName = "NewOutfit", menuName = "Cosmetics/Outfit Data")]
public class OutfitData : ScriptableObject
{
    public string unlockID;                // Matches CasinoReward.unlockID
    public string outfitName;
    public bool unlockedByDefault = false;
    public Material firstPersonArmsMat;    // Swaps sleeve/glove texture on FP arms
    public GameObject fullBodyPrefab;      // Full character mesh (shown during emotes/mirrors)
}
```

Use code with caution.
PlayerOutfitManager.cs (Attach to your Player Root):

```csharp
using System.Collections.Generic;
using UnityEngine;

public class PlayerOutfitManager : MonoBehaviour
{
    public List<OutfitData> allOutfits;
    public SkinnedMeshRenderer firstPersonArmsRenderer; // Your FP viewmodel arms
    public Transform fullBodyAnchor;                    // Spawn point for full body mesh

    private GameObject currentBodyInstance;

    void Start() => EquipOutfit(SaveSystem.Data.equippedOutfitID);

    public void EquipOutfit(string outfitID)
    {
        OutfitData selected = allOutfits.Find(o => o.unlockID == outfitID);
        if (selected == null) return;
        if (!selected.unlockedByDefault && !UnlockManager.IsUnlocked(selected.unlockID)) return;

        // 1. Update First-Person Arms/Gloves immediately
        if (firstPersonArmsRenderer != null && selected.firstPersonArmsMat != null)
            firstPersonArmsRenderer.material = selected.firstPersonArmsMat;

        // 2. Swap Full-Body Mesh (used when camera pulls out for Emotes)
        if (currentBodyInstance != null) Destroy(currentBodyInstance);
        if (selected.fullBodyPrefab != null)
        {
            currentBodyInstance = Instantiate(selected.fullBodyPrefab, fullBodyAnchor);
            SetFullBodyVisible(false); // Hidden in FP so it doesn't clip the camera
        }

        SaveSystem.Data.equippedOutfitID = outfitID;
        SaveSystem.Save();
    }

    public void SetFullBodyVisible(bool visible)
    {
        if (currentBodyInstance != null)
            currentBodyInstance.SetActive(visible);
        if (firstPersonArmsRenderer != null)
            firstPersonArmsRenderer.gameObject.SetActive(!visible);
    }
}
```

Use code with caution.
• Wardrobe Terminal: To let players change clothes in your Hub/Garage, reuse the exact same IInteractable cycling pattern from GarageSpawner.cs—pressing E cycles through unlocked OutfitData items and calls EquipOutfit().

3. First-Person Emote System (EmoteData.cs & PlayerEmoteController.cs)

To let first-person players actually enjoy the dances or taunts they win in the casino, toggle the full-body mesh on and orbit the camera out to a third-person pivot (just like Destiny 2 or Overwatch) whenever they press an emote key (e.g., B or G).
EmoteData.cs (ScriptableObject):

```csharp
using UnityEngine;

[CreateAssetMenu(fileName = "NewEmote", menuName = "Cosmetics/Emote Data")]
public class EmoteData : ScriptableObject
{
    public string unlockID;              // Matches CasinoReward.unlockID
    public string emoteName;
    public bool unlockedByDefault = false;
    public AnimationClip animationClip;  // Humanoid animation clip
    public AudioClip emoteSound;         // Optional music/voice line
}
```

Use code with caution.
PlayerEmoteController.cs (Attach to your Player Root):

```csharp
using System.Collections.Generic;
using UnityEngine;

public class PlayerEmoteController : MonoBehaviour
{
    [Header("References")]
    public List<EmoteData> allEmotes;
    public PlayerOutfitManager outfitManager;
    public Transform thirdPersonEmoteCamPoint; // Empty Transform 2.5m behind/above player
    public MonoBehaviour firstPersonMovement;
    public MonoBehaviour firstPersonLook;

    private Camera mainCam;
    private Vector3 savedCamLocalPos;
    private Quaternion savedCamLocalRot;
    private bool isEmoting = false;

    void Start() => mainCam = Camera.main;

    void Update()
    {
        // Press G to play equipped emote
        if (!isEmoting && Input.GetKeyDown(KeyCode.G))
            StartEmote(SaveSystem.Data.equippedEmoteID);

        // Cancel emote automatically if player tries to move or press Escape
        if (isEmoting && (Mathf.Abs(Input.GetAxisRaw("Horizontal")) > 0.1f ||
                          Mathf.Abs(Input.GetAxisRaw("Vertical")) > 0.1f ||
                          Input.GetKeyDown(KeyCode.Escape)))
        {
            StopEmote();
        }
    }

    public void StartEmote(string emoteID)
    {
        EmoteData emote = allEmotes.Find(e => e.unlockID == emoteID);
        if (emote == null) return;
        if (!emote.unlockedByDefault && !UnlockManager.IsUnlocked(emote.unlockID)) return;

        isEmoting = true;
        firstPersonMovement.enabled = false;
        firstPersonLook.enabled = false;

        // Show full body outfit & hide first-person floating arms
        outfitManager.SetFullBodyVisible(true);

        // Move camera to third-person emote view
        savedCamLocalPos = mainCam.transform.localPosition;
        savedCamLocalRot = mainCam.transform.localRotation;
        mainCam.transform.position = thirdPersonEmoteCamPoint.position;
        mainCam.transform.rotation = thirdPersonEmoteCamPoint.rotation;

        // Play animation on the spawned full-body Animator
        Animator bodyAnim = outfitManager.GetComponentInChildren<Animator>();
        if (bodyAnim != null && emote.animationClip != null)
            bodyAnim.Play(emote.animationClip.name);

        if (emote.emoteSound != null)
            FeedbackManager.Instance?.PlaySFX(emote.emoteSound, 0f);
    }

    public void StopEmote()
    {
        isEmoting = false;
        outfitManager.SetFullBodyVisible(false);

        mainCam.transform.localPosition = savedCamLocalPos;
        mainCam.transform.localRotation = savedCamLocalRot;

        firstPersonMovement.enabled = true;
        firstPersonLook.enabled = true;
    }
}
```

Use code with caution.

Quick Setup Checklist

• Humanoid Rigging: Set your fullBodyPrefab models and animationClip imports to Rig > Animation Type: Humanoid in Unity so every dance or taunt works automatically on every outfit without re-animating per skin.
• Emote Camera Clipping: Run a short Physics.Linecast from the player's head to thirdPersonEmoteCamPoint inside StartEmote() so the camera pulls slightly closer if the player emotes with their back against a wall.
• Casino Integration: In CasinoMachine.GrantReward(), handle RewardType.Outfit and RewardType.Emote with the exact same UnlockManager.UnlockItem(reward.unlockID); line you already use for vehicles and tools.
If

## Integration and review notes (separate from supplied source)

- Preserve both source passages and all six scripts, including the incomplete "Would" and "If". No continuation inferred. They explicitly contradict one another on cosmetic reward channels. The first passage's rare-world-crate-only approach is the proposed integration preference because it is the explicit correction stated at the beginning of this submission and makes exploration meaningful. The later outfit/emote implementation remains useful, but its casino extension is a conflicting alternative, not an approved decision. Do not add outfits/emotes to CasinoReward or grant them as milestones without owner approval. Starter/default cosmetics may be catalog defaults; any further acquisition sources require approval. D-017 still requires an all-in casino win before vehicle purchase. The earlier design did not finalize optional casino tool/currency prizes or cosmetic channels.
- World placement: use existing manifest-first procedural generation and stable authored loot anchors; add a versioned independent cosmetic-loot stream or authoritative persistent loot record. Never roll a fresh crate just by reloading a hub, reconnecting or entering the same room again. Distinguish per-facility, per-run, per-room and hub reset policies; 8%, 5%, 12%, 10–20 locations and max 1 are examples only. A 12% per-room probability differs from 12% per-run. Ensure 0% really never spawns and 100% always does; validate bounds, null/duplicate anchors, compatible geometry, walkable reach, safe access, collider clearance and optional side-route feasibility. Do not place rewards outside reachable play space or block required traversals. Host authorizes and replicates each stable crate ID; solo uses same rules.
- Crate rewards: isOpened is a local transient flag, not a durable authority or contention lock. Use a revisioned host request with sender/reach/LOS checks and a persisted one-time opening transaction. Decide whether the crate rewards the opener, all eligible crew members or individual loot claims; avoid one client stealing all rewards or duplicate claims after reconnect. Validate catalog IDs/categories, duplicates and null entries. A filtered crate pool being empty does not establish that every game cosmetic is owned. Distinguish genuinely exhausted eligible pool from misconfigured empty pool. Fallback 1000 coins is unapproved tuning and could undermine work-to-vehicle progression or invite reload farming. Preserve duplicate protection per profile, no permanent rewards on failed runs unless approved, and atomic persistence of the crate claim, unlock or fallback. Play sound/toast/visuals only on accepted outcome; replicate open lid and extinguished beacon to late joiners without replaying reward. Avoid double toasts through both UnlockManager and direct HUD calls.
- Cosmetic data: immutable OutfitData/EmoteData definitions, stable typed IDs and verified asset registry. Separate owned entitlement, equipped selection and visual appearance from gameplay stats, wounds and vehicle eligibility. Save equipped IDs per profile using the unified versioned atomic save approach, validate entitlement and default fallback after missing content/migration. Do not mutate shared definitions or grant gameplay advantages through cosmetics. Use validated local profiles and host replicated cosmetic selections; avoid reading another player's local save.
- Outfit presentation: preserve existing player prefab, controller, network identity and skeleton. Prefer compatible modular clothing/material slots on a canonical rig over replacing the entire player; do not hide remote player bodies while the local owner's camera is in first person. Use camera culling/layers for local viewmodels, third-person world representation for other players, and maintain equipment, hitboxes, injury/limb state and held items. Validate body mesh, skin weights, bone mappings, material slots, LODs, clipping and outfit compatibility before swapping. Avoid leaking instantiated materials and unnecessary whole-body replacement. Support missing asset fallback, safe swaps and persisted equipment without saving again on every scene initialization.
- Emotes: use existing Input System and local-owner camera/input state, never Camera.main as ownership. Coordinate with pause, vehicles, casino seating, tools, death and other action states. A public StartEmote needs a re-entry guard; repeated starts can overwrite original camera state. Save/restore actual previous state; stop automatically at clip end or cancellation, damage, movement, disconnect, scene unload or disabled component. Use explicit animator state mapping or validated playable clips, not assume Animator.Play(clip.name) creates a controller state; target the intended body animator rather than arbitrary children. Validate rig/avatar and animation compatibility; humanoid import alone does not guarantee retargeting. Separate cosmetic root motion from authoritative movement. Replicate accepted emote ID/timing to peers; only local camera pulls out, world body stays visible. Use continuous collision-aware camera placement with a safe fallback and do not permit third-person wall peeking or exploitative vision in horror gameplay. Consider restricting camera-out emotes to safe hubs pending owner approval. Add reduced-motion, audio volume and optional camera-mode settings. Do not globally pause host simulation for an emote.
- Studio contracts: canonical player skeleton, first-person sleeves/gloves and modular world clothing, body/limb variants, garment masks and skin weights, validated humanoid avatar and emote animation clips, hand/tool anchors, material variants, LOD and provenance; crate shell, hinged lid pivot, interaction marker, collider, audio/VFX anchors, beacon and open/closed state. Reuse original or verified freely licensed assets and animation/audio; no copyrighted dances/music or branded outfits assumed licensed. Do not introduce paid tools.
- Acceptance: deterministic placement/replay, 0/100 percent endpoints, reload/reconnect and late-join state, unreachable anchors, null catalogs, two-player crate contention, duplicate-free draws, pool exhaustion, atomic grant recovery, unknown/unowned equip IDs, outfit save/load and missing assets, local/remote visibility, rig/animation correctness, camera clipping, all exit/cancel paths and no movement softlocks. Test actual Unity 6000.6.7f1 standalone and NGO sessions; separate Studio asset validation from gameplay acceptance. No implementation, test results, roadmap/decision changes or purchases claimed by this intake; $0 additional budget.
