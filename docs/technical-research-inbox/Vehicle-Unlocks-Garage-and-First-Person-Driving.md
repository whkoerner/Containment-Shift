# Vehicle unlocks, garage spawning and first-person driving

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; not compiled or integrated. Related: [Casino Vehicle Rewards and Roguelike Architecture](Casino-Vehicle-Rewards-and-Roguelike-Architecture.md), [First-Person Casino Roulette and Blackjack](First-Person-Casino-Roulette-and-Blackjack.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33), P06-M02-T01 and P06-M02-T03.

## Original pasted research

To connect your casino's UnlockManager to drivable 3D vehicles, use a VehicleData ScriptableObject paired with a persistent UnlockManager and a 3D Garage Spawner terminal that instantiates unlocked vehicle prefabs and hands off camera/input control when the player enters them.
Here is the complete, modular C# setup that plugs directly into the unlockID system you built for your casino.

1. Persistent Save & Unlock Manager (UnlockManager.cs)

This static class bridges your Casino, Garage, and future Roguelike Mode. It saves unlocked IDs using PlayerPrefs (or JSON) so vehicles stay unlocked across game sessions.

```csharp
using System.Collections.Generic;
using UnityEngine;

public static class UnlockManager
{
    private static HashSet<string> unlockedIDs = new HashSet<string>();
    private static bool isLoaded = false;

    public static void UnlockItem(string id)
    {
        if (string.IsNullOrEmpty(id)) return;
        LoadIfNeeded();

        if (unlockedIDs.Add(id))
        {
            PlayerPrefs.SetInt($"Unlock_{id}", 1);
            PlayerPrefs.Save();
            Debug.Log($"Unlocked new item: {id}");
        }
    }

    public static bool IsUnlocked(string id)
    {
        LoadIfNeeded();
        return unlockedIDs.Contains(id);
    }

    // Optional: Call this at startup to register all VehicleData IDs
    public static void SyncVehicleList(List<VehicleData> allVehicles)
    {
        foreach (var v in allVehicles)
        {
            if (v.unlockedByDefault || PlayerPrefs.GetInt($"Unlock_{v.unlockID}", 0) == 1)
                unlockedIDs.Add(v.unlockID);
        }
        isLoaded = true;
    }

    private static void LoadIfNeeded()
    {
        if (!isLoaded) isLoaded = true;
    }
}
```

Use code with caution.

2. Vehicle Data Asset (VehicleData.cs)

Create a ScriptableObject for each car in your game. Make sure the unlockID matches the exact string you put in your CasinoReward assets (e.g., "car_sports_01").

```csharp
using UnityEngine;

[CreateAssetMenu(fileName = "NewVehicle", menuName = "Vehicles/Vehicle Data")]
public class VehicleData : ScriptableObject
{
    public string unlockID;              // Must match CasinoReward.unlockID
    public string displayName;
    public bool unlockedByDefault = false;
    public GameObject drivablePrefab;    // Your 3D vehicle prefab with WheelColliders
}
```

Use code with caution.

3. 3D Garage Spawner Terminal (GarageSpawner.cs)

Place a 3D console or pedestal in your garage and attach this script. Using your existing IInteractable raycast system, the player can cycle through unlocked cars or spawn them directly onto a garage pad.

```csharp
using System.Collections.Generic;
using UnityEngine;

public class GarageSpawner : MonoBehaviour, IInteractable
{
    [Header("Garage Setup")]
    public List<VehicleData> allVehicles;
    public Transform spawnPoint;          // Empty Transform on the garage floor

    private int currentIndex = 0;
    private GameObject activeVehicleInstance;

    void Start()
    {
        UnlockManager.SyncVehicleList(allVehicles);
        SpawnCurrentVehicle();
    }

    public string GetPromptText()
    {
        VehicleData current = allVehicles[currentIndex];
        return UnlockManager.IsUnlocked(current.unlockID)
            ? $"Press E to Cycle Vehicle ({current.displayName})"
            : $"Locked: Win {current.displayName} in Casino!";
    }

    // Pressing E cycles to the next unlocked vehicle and spawns it
    public void Interact()
    {
        for (int i = 1; i <= allVehicles.Count; i++)
        {
            int nextIndex = (currentIndex + i) % allVehicles.Count;
            if (UnlockManager.IsUnlocked(allVehicles[nextIndex].unlockID))
            {
                currentIndex = nextIndex;
                SpawnCurrentVehicle();
                return;
            }
        }
    }

    public void SpawnCurrentVehicle()
    {
        if (activeVehicleInstance != null)
            Destroy(activeVehicleInstance);

        VehicleData selected = allVehicles[currentIndex];
        if (UnlockManager.IsUnlocked(selected.unlockID) && selected.drivablePrefab != null)
        {
            activeVehicleInstance = Instantiate(selected.drivablePrefab, spawnPoint.position, spawnPoint.rotation);
        }
    }
}
```

Use code with caution.

4. First-Person Enter / Exit Vehicle (VehicleSeat.cs)

Attach this to your drivable vehicle prefab (with a collider on the driver's door) so the player can walk up in first person, press E to hop into the driver's seat, and press E again to exit.

```csharp
using UnityEngine;

public class VehicleSeat : MonoBehaviour, IInteractable
{
    [Header("Seats & Controllers")]
    public Transform driverSeatPoint;      // Inside the cockpit/cab
    public Transform exitPoint;            // Just outside the driver's door
    public MonoBehaviour carController;    // Your vehicle driving script (disabled by default)

    private GameObject playerObj;
    private bool isDriving = false;

    public string GetPromptText() => isDriving ? "" : "Press E to Drive";

    public void Interact()
    {
        if (!isDriving) EnterVehicle();
    }

    void Update()
    {
        if (isDriving && Input.GetKeyDown(KeyCode.E))
            ExitVehicle();
    }

    private void EnterVehicle()
    {
        isDriving = true;
        playerObj = Camera.main.transform.root.gameObject;

        // Disable first-person movement/character controller & parent player to seat
        if (playerObj.TryGetComponent(out CharacterController cc)) cc.enabled = false;
        playerObj.transform.SetParent(driverSeatPoint);
        playerObj.transform.localPosition = Vector3.zero;
        playerObj.transform.localRotation = Quaternion.identity;

        carController.enabled = true;
    }

    private void ExitVehicle()
    {
        isDriving = false;
        carController.enabled = false;

        playerObj.transform.SetParent(null);
        playerObj.transform.position = exitPoint.position;
        if (playerObj.TryGetComponent(out CharacterController cc)) cc.enabled = true;
    }
}
```

Use code with caution.

Quick Integration Checklist

• Prefab Setup: On each drivablePrefab, ensure carController.enabled starts unchecked in the Inspector so the car doesn't drive away before the player gets in.
• Wheel Physics: If you haven't built carController yet, attach a Rigidbody (mass 1200–1500) and four WheelCollider components to your vehicle prefab, or drop in Unity's free Standard Assets / Starter Assets vehicle controller.
With

## Integration and review notes (separate from original)

- Source ends with incomplete "With"; no continuation inferred. All four scripts are preserved as research, not working production code.
- D-017 requires an all-in casino win before purchase. Distinguish eligibility to buy, completed purchase/ownership and permission to spawn or drive. Default unlocks or direct casino grants must not bypass that goal. Reuse the existing shift settlement and one shared career ledger; do not establish a parallel static economy.
- Persistence defect: LoadIfNeeded merely sets a flag and does not read persisted IDs. SyncVehicleList restores only vehicle IDs; tools and other rewards are not restored, and static state can bleed between profiles or runs. Use immutable ScriptableObject definitions with stable validated IDs and versioned, atomic save records scoped to the correct career/profile. PlayerPrefs can support disposable local tests/preferences, not authoritative co-op ownership. Test fresh process reload, save recovery, duplicate grants, profile/run reset and migration.
- Garage: validate nonempty catalog, unique IDs, references and spawn point; choose a valid unlocked vehicle or show a clear empty state. Never destroy an occupied vehicle or replace a vehicle before validating the replacement and safe spawn. Use host-owned spawn/despawn requests, pad clearance, stable vehicle identity and contention checks. Respect vehicle ownership and passenger access rules once approved. Test missing assets, locked choices, blocked pads, simultaneous requests and disconnect.
- Seat: Camera.main.transform.root is not a reliable player identity (and after parenting can resolve the vehicle root). Use the authenticated local player's interaction context and existing Input System/CoopPlayerMotor. Disabling CharacterController alone does not suppress movement or camera scripts. Use a seat-scoped input state, camera mount and host-owned seat lease. Do not arbitrarily reparent a networked player; follow NGO network parenting/transform authority contracts. Prevent the entry E press from immediately triggering exit. Restore prior state on exit, disconnect, vehicle removal and scene transition; check collision-safe exit alternatives and vehicle speed. Only the authorized driver controls a vehicle. Test two players competing for one seat, passenger behavior, late join and reconnect; use local presentation separate from host-owned physics state.
- Vehicle physics: first benchmark one car graybox using built-in WheelColliders and Rigidbody. The mass range is an illustrative tuning starting point, not a universal requirement. Trucks need different mass and handling; motorcycles need a separate balance, steering and two-wheel approach. Evaluate free controllers only after verifying availability, exact Unity 6000.6.7f1 compatibility, license and asset rights; the pasted Standard Assets / Starter Assets controller claim is unverified. No paid dependency.
- Studio asset contract: chassis/body, separate wheels with correct pivot/axes and radius, steering and suspension anchors, interior camera mount, driver/passenger seats, exit anchors, colliders, materials, LODs, scale, provenance and optional damage components. Start with placeholders independent of finished art. Source legally usable free models or original assets.
- Acceptance: engine-free ownership/purchase/save tests; Unity compile, solo driving/garage and actual standalone road loop; co-op authority, safe exit and reconnect validation. Separate test evidence from implementation claims. Preserve existing gameplay, generation and Studio branches; $0 additional cost.
