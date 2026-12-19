# Radial emote wheel, wardrobe terminal and moving-part crate radar

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; not compiled or integrated. Related: [Rare Cosmetic Crates, Outfits and First-Person Emotes](Rare-Cosmetic-Crates-Outfits-and-First-Person-Emotes.md), [First-Person Roguelike Modular Tools and Run Progression](First-Person-Roguelike-Modular-Tools-and-Run-Progression.md), [Unified JSON Save, Reactive HUD and Feedback](Unified-JSON-Save-Reactive-HUD-and-Feedback.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33).

## Original pasted research

tie your rare cosmetic crates into your gameplay loop, build a Radial Emote Wheel + 3D Wardrobe Booth to equip your finds, and add a CrateRadarTool with a rotating antenna/needle that beeps faster as you get closer to a spawned crate.

1. Radial Emote Wheel & 3D Wardrobe Booth

Since players collect outfits and emotes from rare crates, give them clean ways to equip both without digging through pause menus.

A. Hold-to-Open Radial Emote Wheel (EmoteWheelUI.cs)

Attach this to a UI Canvas panel containing up to 6 wedge/button slots arranged in a circle. Holding G unlocks the cursor and opens the wheel; releasing G plays whichever unlocked emote your mouse is hovering over.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class EmoteWheelUI : MonoBehaviour
{
    public GameObject wheelPanel;
    public PlayerEmoteController emoteController;
    public Button[] wheelSlots;            // Assign 6 UI buttons arranged in a circle
    public Text[] slotLabels;              // Assign labels on each button

    private readonly List<EmoteData> availableEmotes = new List<EmoteData>();
    private int hoveredIndex = -1;

    void Start() => wheelPanel.SetActive(false);

    void Update()
    {
        if (Input.GetKeyDown(KeyCode.G)) OpenWheel();
        if (Input.GetKeyUp(KeyCode.G) && wheelPanel.activeSelf) CloseAndPlay();
    }

    private void OpenWheel()
    {
        availableEmotes.Clear();
        foreach (var emote in emoteController.allEmotes)
        {
            if (emote.unlockedByDefault || UnlockManager.IsUnlocked(emote.unlockID))
                availableEmotes.Add(emote);
        }

        for (int i = 0; i < wheelSlots.Length; i++)
        {
            if (i < availableEmotes.Count)
            {
                wheelSlots[i].gameObject.SetActive(true);
                slotLabels[i].text = availableEmotes[i].emoteName;
                int idx = i;
                // Hook Unity EventTrigger PointerEnter on each button to call SetHovered(idx)
            }
            else
            {
                wheelSlots[i].gameObject.SetActive(false);
            }
        }

        hoveredIndex = -1;
        wheelPanel.SetActive(true);
        Cursor.lockState = CursorLockMode.None;
        Cursor.visible = true;
    }

    public void SetHovered(int index) => hoveredIndex = index;

    private void CloseAndPlay()
    {
        wheelPanel.SetActive(false);
        Cursor.lockState = CursorLockMode.Locked;
        Cursor.visible = false;

        if (hoveredIndex >= 0 && hoveredIndex < availableEmotes.Count)
        {
            string chosenID = availableEmotes[hoveredIndex].unlockID;
            SaveSystem.Data.equippedEmoteID = chosenID;
            SaveSystem.Save();
            emoteController.StartEmote(chosenID);
        }
    }
}
```

Use code with caution.
• Quick UI Hook: Add an EventTrigger component to each of your 6 wheel buttons with a Pointer Enter event calling EmoteWheelUI.SetHovered(0..5).

B. 3D Wardrobe Booth (WardrobeTerminal.cs)

Place a 3D mannequin stand or closet door on the Interactable layer in your Hub. Pressing E cycles through unlocked outfits and updates both your first-person sleeves and full-body mesh immediately.

```csharp
using System.Collections.Generic;
using UnityEngine;

public class WardrobeTerminal : MonoBehaviour, IInteractable
{
    public PlayerOutfitManager outfitManager;
    private int currentIndex = 0;

    public string GetPromptText()
    {
        var list = outfitManager.allOutfits;
        if (list.Count == 0) return "";
        OutfitData current = list[currentIndex];
        return UnlockManager.IsUnlocked(current.unlockID) || current.unlockedByDefault
            ? $"Press E to Equip Outfit ({current.outfitName})"
            : $"Locked: Find {current.outfitName} in Rare Crates!";
    }

    public void Interact()
    {
        var list = outfitManager.allOutfits;
        for (int i = 1; i <= list.Count; i++)
        {
            int next = (currentIndex + i) % list.Count;
            if (list[next].unlockedByDefault || UnlockManager.IsUnlocked(list[next].unlockID))
            {
                currentIndex = next;
                outfitManager.EquipOutfit(list[currentIndex].unlockID);
                GameHUDManager.Instance?.ShowToast($"EQUIPPED: {list[currentIndex].outfitName.ToUpper()}");
                return;
            }
        }
    }
}
```

Use code with caution.

2. Moving-Part Crate Radar Tool (CrateRadarTool.cs)

This brings your moving/disconnecting 3D tool architecture directly into cosmetic hunting. Model a handheld scanner with a spinning radar dish and a rotating signal needle (each parented to its own pivot/bone), plus a detachable battery pack on detachSocket.

```csharp
using UnityEngine;

public class CrateRadarTool : MonoBehaviour
{
    [Header("Moving 3D Parts")]
    public Transform spinningDish;          // Spins continuously while scanning
    public Transform signalNeedle;          // Rotates 0° to 180° based on proximity
    public Transform detachBatterySocket;   // Optional detachable battery cell
    public GameObject batteryPrefab;

    [Header("Scanner Settings")]
    public float maxDetectionRange = 80f;
    public AudioClip pingBeepClip;

    private CosmeticLootCrate nearestCrate;
    private float nextPingTime;
    private float scanRefreshTimer;

    void Update()
    {
        // 1. Spin radar dish steadily
        if (spinningDish != null)
            spinningDish.Rotate(0f, 180f * Time.deltaTime, 0f, Space.Self);

        // 2. Refresh nearest unopened crate every 0.5s (avoids expensive FindObjects every frame)
        scanRefreshTimer -= Time.deltaTime;
        if (scanRefreshTimer <= 0f)
        {
            scanRefreshTimer = 0.5f;
            nearestCrate = FindNearestUnopenedCrate();
        }

        // 3. Calculate proximity (0 = out of range, 1 = right next to crate)
        float proximity = 0f;
        if (nearestCrate != null)
        {
            float dist = Vector3.Distance(transform.position, nearestCrate.transform.position);
            proximity = Mathf.Clamp01(1f - (dist / maxDetectionRange));
        }

        // 4. Rotate physical signal needle on the tool's dial
        if (signalNeedle != null)
        {
            float targetAngle = Mathf.Lerp(-80f, 80f, proximity);
            Quaternion targetRot = Quaternion.Euler(0f, 0f, -targetAngle);
            signalNeedle.localRotation = Quaternion.Slerp(signalNeedle.localRotation, targetRot, Time.deltaTime * 8f);
        }

        // 5. Beep faster as proximity increases (every 1.5s far away -> every 0.15s right on top)
        if (proximity > 0.05f && Time.time >= nextPingTime)
        {
            float interval = Mathf.Lerp(1.5f, 0.15f, proximity);
            nextPingTime = Time.time + interval;
            FeedbackManager.Instance?.PlaySFX(pingBeepClip, 0.02f);
        }
    }

    private CosmeticLootCrate FindNearestUnopenedCrate()
    {
        CosmeticLootCrate[] crates = FindObjectsByType<CosmeticLootCrate>(FindObjectsSortMode.None);
        CosmeticLootCrate best = null;
        float bestDist = maxDetectionRange;

        foreach (var crate in crates)
        {
            if (!crate.enabled || string.IsNullOrEmpty(crate.GetPromptText())) continue;
            float d = Vector3.Distance(transform.position, crate.transform.position);
            if (d < bestDist)
            {
                bestDist = d;
                best = crate;
            }
        }
        return best;
    }
}
```

Use code with caution.

How It Fits Into Your Tool System

• Create a ToolData asset for the Crate Radar (either unlocked by default so players always have a way to hunt rare crates, or won in the Casino as a high-tier utility tool).
• Add CrateRadarTool onto the firstPersonPrefab of that ToolData asset so whenever the player scrolls to it with PlayerToolHolder, the dish spins up and starts pinging if a rare crate spawned in that map load.
You now have the complete end-to-end architecture for your entire game: Rigged Moving/Disconnecting Tools, 4 First-Person Casino Games, Arcade Drivable Vehicles, Roguelike Rooms & Upgrade Drafts, Rare World Cosmetic Crates, and a JSON Save + HUD System.

## Integration and review notes (separate from supplied source)

- The new submission continues the rare-world-crate cosmetic acquisition proposal. Preserve it as a candidate, not a finalized design decision. D-017 remains authoritative; no cosmetic or tool reward changes may bypass the mandatory casino win before vehicle purchase.
- Emote wheel: reuse the existing local-owner Input System and explicit input/camera contexts. The prior PlayerEmoteController starts an emote on G key-down, which conflicts with the proposed hold-G wheel. Consolidate these bindings so only release/confirmed selection initiates playback. Prevent opening while seated, driving, paused, incapacitated or in incompatible gameplay states. Capture and restore previous cursor and input state rather than always forcing locked. Support cancel, neutral center, pointer exit, lost focus, scene unload, disabled UI, keyboard/controller selection, and accessibility settings. Reset hover each open and clear it on pointer exit. Validate references and indices against visible slots; support more than six unlocked emotes through configurable favorites/pages. Do not expose hidden entries through stale callbacks. Persist the equipped stable ID only after validated selection; distinguish equipping from playing. Remote peers receive approved emote state, not local UI/camera changes. Use existing emote cancellation and camera obstruction safeguards.
- Wardrobe: use the interacting player's authenticated outfit context instead of binding a shared terminal to one arbitrary player manager. Validate catalog IDs, null entries, selection bounds, ownership and compatible assets. The sample prompt describes the current item while Interact cycles to a different one; display the actual next selection or use an explicit preview/confirm flow. Preserve current selection on failure and only show a success toast after equip succeeds. Keep clothing cosmetic, retain authoritative injury/equipment state and world representations, and use atomic per-profile persistence. Provide a no-unlocked-items state and graceful fallback when an asset is missing. Coordinate shared interaction contracts with existing agents.
- Scanner: the source uses FindObjectsByType every 0.5 s and infers crate state from a localized prompt string. Prefer a scene-scoped authoritative registry of eligible unopened crate IDs with explicit open/detection state, spatial query or room-index filtering, and lifecycle updates. Validate positive finite range and refresh/ping intervals. Clear invalid, opened, despawned or inaccessible targets immediately; do not continue pinging a stale target. Decide whether Euclidean proximity, graph/path proximity, floor separation, obstruction and interference should affect readings. A straight-line nearest crate may be separated by a wall or floor. Use a meaningful signal that encourages exploration without guaranteeing secret locations or leaking hidden host state. Avoid automatically revealing all crate coordinates to clients; replicate bounded authorized readings if hidden placement is important. Scan only while equipped, powered and permitted, with host validation if readings affect gameplay, and stop audio/animation on unequip, pause, scene exit, death or disconnect. Solo should reuse the same domain behavior.
- The dish and needle are visual motion only; the pasted detachBatterySocket and batteryPrefab fields are unused and no battery consumption, attachment, recharge, detach or replacement logic is implemented. Integrate the existing tool/attachment contract with stable part IDs, resource accounting and one attachment per socket. Do not create a separate battery inventory. Preserve authored pivot axes and rest transforms; derive needle rotation relative to the authored rest pose rather than overwriting arbitrary local orientation. The sample needle traverses -80 to +80 degrees (160 degrees), not the stated 180. Beep thresholds, range, cadence and rarity are tuning proposals. At 0.05 proximity threshold the outermost portion of the stated range is silent. Use independent presentation audio and rate limits; if beeps alert sound-reactive entities, emit a separately approved authoritative noise event. Support visual signal and adjustable audio for hearing accessibility. Default unlock versus casino utility-tool unlock is undecided; consider starter availability only after playtesting.
- Studio asset specification candidate: handheld scanner body, rotating dish/antenna, needle and dial, separate battery, keyed battery socket, grip and hand alignment, screen/indicator markings, separate pivots and rest axes, first-person/world meshes and animation states (idle, scan, equip, detach/reload, depleted), collider, LODs, materials, UVs and verified provenance. Wardrobe booth: body, optional animated door, mannequin/preview anchor, interaction point and collider. Emote wheel: data-driven icon/label slots, focus and cancellation states. Use free commercially permitted assets or original work and graybox prototypes before finished assets.
- Acceptance: test empty/short/large emote catalogs, stale and hidden selection, key conflict, cancel and lost-focus recovery, equip validation and per-player ownership, local/remote visibility, nearest eligible crate, zero/out-of-range behavior, opened crate and scene cleanup, equip/unequip and battery depletion, signal monotonicity, simultaneous scanners, stable spawn/claim identity, CPU and audio budgets. Validate actual Unity standalone and NGO sessions separately from Studio asset import. No new dependencies, implementation, testing or roadmap changes in this intake. The original source's "complete end-to-end architecture" claim is aspirational, not evidence of working gameplay. $0 additional budget.
