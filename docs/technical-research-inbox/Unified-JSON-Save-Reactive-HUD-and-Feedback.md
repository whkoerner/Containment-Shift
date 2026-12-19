# Unified JSON save, reactive HUD, audio/VFX feedback and integration checklist

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; not compiled or integrated. Related: [Roguelike Economy, NavMesh Waves and Upgrade Draft](Roguelike-Economy-NavMesh-Waves-and-Upgrade-Draft.md), [Vehicle Unlocks, Garage and First-Person Driving](Vehicle-Unlocks-Garage-and-First-Person-Driving.md), [Arcade Vehicle Sphere Motor and Driving Physics](Arcade-Vehicle-Sphere-Motor-and-Driving-Physics.md), [First-Person Casino Roulette and Blackjack](First-Person-Casino-Roulette-and-Blackjack.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33), P06-M02-T01–T05.

## Original pasted research

round out your project for playtesting and release, replace PlayerPrefs with a single atomic JSON save file (SaveSystem.cs) and wire up a reactive HUD/Sign binder (GameHUDManager.cs) so your coins, unlocks, interact prompts, and win notifications update automatically across the Casino, Garage, and Roguelike scenes.

1. Unified JSON Save System (SaveSystem.cs)

Instead of scattering keys across PlayerPrefs, store coins and unlocked IDs in a single savegame.json inside Application.persistentDataPath. This keeps your Casino, Garage, and Roguelike progress in one human-readable file that is easy to back up or wipe during testing.

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

[Serializable]
public class GameSaveData
{
    public int coins = 500;
    public List<string> unlockedIDs = new List<string>();
}

public static class SaveSystem
{
    private static readonly string FilePath = Path.Combine(Application.persistentDataPath, "savegame.json");
    private static GameSaveData cachedData;

    public static GameSaveData Data
    {
        get
        {
            if (cachedData == null) Load();
            return cachedData;
        }
    }

    public static void Save()
    {
        try
        {
            string json = JsonUtility.ToJson(Data, true);
            File.WriteAllText(FilePath, json);
        }
        catch (Exception e)
        {
            Debug.LogError($"Failed to save game: {e.Message}");
        }
    }

    public static void Load()
    {
        if (File.Exists(FilePath))
        {
            try
            {
                string json = File.ReadAllText(FilePath);
                cachedData = JsonUtility.FromJson<GameSaveData>(json) ?? new GameSaveData();
            }
            catch
            {
                cachedData = new GameSaveData();
            }
        }
        else
        {
            cachedData = new GameSaveData();
            Save();
        }
    }

    public static void ResetSave()
    {
        cachedData = new GameSaveData();
        Save();
    }
}
```

Use code with caution.

Updating PlayerEconomy & UnlockManager to Use SaveSystem

Swap the storage lines in the two static classes you built earlier so every existing script works without changing a single method signature:
• In PlayerEconomy.cs:
    • Coins getter: return SaveSystem.Data.coins;
    • Coins setter: SaveSystem.Data.coins = Mathf.Max(0, value); SaveSystem.Save(); OnCoinsChanged?.Invoke(SaveSystem.Data.coins);
• In UnlockManager.cs:
    • Add an event: public static event Action<string> OnItemUnlocked;
    • In UnlockItem(string id): check if (!SaveSystem.Data.unlockedIDs.Contains(id)), add it to SaveSystem.Data.unlockedIDs, call SaveSystem.Save(), and invoke OnItemUnlocked?.Invoke(id);.
    • In IsUnlocked(string id): return SaveSystem.Data.unlockedIDs.Contains(id);

2. Reactive HUD & Casino Sign Binder (GameHUDManager.cs)

Attach this to your main UI Canvas in both your Hub and Roguelike scenes. It listens to PlayerEconomy and UnlockManager events to update your coin counter and pop up a toast banner whenever the player wins a vehicle, tool, or coin payout.

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.UI; // Swap to TMPro and TMP_Text if using TextMeshPro

public class GameHUDManager : MonoBehaviour
{
    public static GameHUDManager Instance { get; private set; }

    [Header("HUD Elements")]
    public Text coinCounterText;
    public Text interactPromptText;

    [Header("Win / Unlock Toast")]
    public GameObject toastPanel;
    public Text toastMessageText;
    public float toastDuration = 3.5f;

    private Coroutine toastRoutine;

    void Awake()
    {
        Instance = this;
        if (toastPanel != null) toastPanel.SetActive(false);
    }

    void OnEnable()
    {
        PlayerEconomy.OnCoinsChanged += UpdateCoinUI;
        UnlockManager.OnItemUnlocked += ShowUnlockToast;
        UpdateCoinUI(PlayerEconomy.Coins);
    }

    void OnDisable()
    {
        PlayerEconomy.OnCoinsChanged -= UpdateCoinUI;
        UnlockManager.OnItemUnlocked -= ShowUnlockToast;
    }

    public void SetInteractPrompt(string prompt)
    {
        if (interactPromptText == null) return;
        interactPromptText.text = prompt;
        interactPromptText.gameObject.SetActive(!string.IsNullOrEmpty(prompt));
    }

    public void ShowToast(string message)
    {
        if (toastPanel == null || toastMessageText == null) return;
        if (toastRoutine != null) StopCoroutine(toastRoutine);
        toastRoutine = StartCoroutine(ToastRoutine(message));
    }

    private void UpdateCoinUI(int newBalance)
    {
        if (coinCounterText != null)
            coinCounterText.text = $"Coins: {newBalance:N0}";
    }

    private void ShowUnlockToast(string unlockID)
    {
        ShowToast($"NEW UNLOCK: {unlockID.ToUpper()}!");
    }

    private IEnumerator ToastRoutine(string message)
    {
        toastMessageText.text = message;
        toastPanel.SetActive(true);
        yield return new WaitForSecondsRealtime(toastDuration);
        toastPanel.SetActive(false);
    }
}
```

Use code with caution.

3. Connecting Your Crosshair Prompt (PlayerInteractor.cs)

Update your PlayerInteractor.Update() loop from earlier so the crosshair prompt appears when looking at any casino machine, table, garage console, or vehicle door—and clears automatically when looking away:
This response stopped early. Try again for a full response, or ask a follow-up.

Both

To polish your game with audio/particle juice and catch the most common compiler and Inspector integration snags before you hit Play, add a central FeedbackManager for sound/VFX bursts and run through the quick wiring checklist below.

1. Audio & Particle Juice (FeedbackManager.cs + Hooks)

Instead of scattering AudioSource and ParticleSystem references across every single script, use a lightweight singleton for one-shot sounds and world-space particle bursts, plus a continuous pitch-shifting engine loop on your car.

```csharp
using UnityEngine;

public class FeedbackManager : MonoBehaviour
{
    public static FeedbackManager Instance { get; private set; }

    [Header("Audio")]
    public AudioSource sfxSource;
    public AudioClip coinWinClip;
    public AudioClip jackpotUnlockClip;
    public AudioClip wheelTickClip;
    public AudioClip toolUseClip;
    public AudioClip toolDetachClip;

    [Header("Particle Prefabs")]
    public ParticleSystem confettiBurstPrefab;
    public ParticleSystem sparkHitPrefab;

    void Awake() => Instance = this;

    public void PlaySFX(AudioClip clip, float pitchVariance = 0.05f)
    {
        if (sfxSource == null || clip == null) return;
        sfxSource.pitch = Random.Range(1f - pitchVariance, 1f + pitchVariance);
        sfxSource.PlayOneShot(clip);
    }

    public void SpawnVFX(ParticleSystem prefab, Vector3 position, Quaternion rotation)
    {
        if (prefab == null) return;
        ParticleSystem vfx = Instantiate(prefab, position, rotation);
        Destroy(vfx.gameObject, 3f);
    }
}
```

Use code with caution.

Where to Plug It In

• Casino Wins (CasinoMachine.FinishSpin & GameHUDManager.ShowUnlockToast): Call FeedbackManager.Instance?.PlaySFX(FeedbackManager.Instance.jackpotUnlockClip); and spawn confettiBurstPrefab right above the machine or table.
• Prize Wheel & Roulette Ticks: In your rotation loop, track Mathf.FloorToInt(currentAngle / stepAngle). Whenever that integer changes from the previous frame, fire PlaySFX(wheelTickClip, 0.02f) so the wheel clicks physically past every peg.
• Custom Tools (ToolController.cs):
    • Inside UseTool(): Play toolUseClip and spawn sparkHitPrefab at hit.point (Quaternion.LookRotation(hit.normal)).
    • Inside DisconnectPart(): Play toolDetachClip for a crisp mechanical eject sound.
• Arcade Vehicle Engine Pitch (ArcadeCarController.cs): Attach a looping AudioSource (loop = true, playOnAwake = true) to carVisuals and add one line inside Update():
engineSource.pitch = Mathf.Lerp(0.8f, 2.2f, motorSphere.linearVelocity.magnitude / maxSpeed);

2. Integration & Compiler Troubleshooting Checklist

When stitching all these modular scripts together for the first time, watch out for these five exact gotchas:

Issue / Error	Cause	Fix
CS1061: 'Rigidbody' does not contain a definition for 'linearVelocity'	You are using Unity 2022.3 LTS or older (linearVelocity and linearDamping were introduced in Unity 6).	In ArcadeCarController.cs, replace linearVelocity with velocity and linearDamping with drag.
CS0246: The type or namespace name 'NavMeshSurface' could not be found	Unity's modern NavMeshSurface component lives in the Unity.AI.Navigation namespace/package.	Open Window > Package Manager, install AI Navigation, and add using Unity.AI.Navigation; if referencing it in code.
Raycasts hit the Player or Car instead of Buttons/Enemies	The raycast starts inside the player's own CharacterController capsule or hits the car's trigger collider.	Set your Player GameObject to the Ignore Raycast layer, and filter PlayerInteractor strictly to your custom Interactable layer mask.
TableCameraController or VehicleSeat leaves cursor locked / camera stuck	mouseLook or playerMovement wasn't assigned in the Inspector, or Camera.main lacked the MainCamera tag.	Verify your first-person camera has the MainCamera tag, and drag your movement/look components into both TableCameraController and VehicleSeat.
Car drives away empty or spins in circles on spawn	ArcadeCarController was left enabled on the prefab, or MotorSphere doesn't have Freeze Rotation checked.	Uncheck ArcadeCarController on the prefab (so VehicleSeat enables it on entry), and check Freeze Rotation X, Y, Z on MotorSphere's Rigidbody.

As you start wiring everything up in Unity, let me know:

## Integration and review notes (separate from supplied source)

- The crosshair prompt section is truncated and no replacement PlayerInteractor code is supplied. The source also ends with an incomplete invitation; no missing text inferred. The three supplied scripts are research examples, not tested implementations.
- Critical save defect: despite the introduction calling it atomic, File.WriteAllText overwrites the live save directly. Power loss, interruption, disk exhaustion or concurrent writes can truncate or corrupt it. Implement a single serialized writer and a versioned validated snapshot, write a temporary sibling file, flush it, then use a platform-validated atomic replace/rename strategy with a last-known-good backup and recovery procedure. Test failure injection at each write/replace boundary on the actual target filesystem. Do not silently replace corrupted progress with starter funds; preserve damaged files and expose recovery. Report write failures to callers rather than logging and treating the transaction as saved. Restrict ResetSave to an explicit confirmed debug/profile reset. Do not confuse a plain JSON file with tamper protection.
- Reconcile the provisional Flux ledger in #31 and D-017 before implementing one economy. Keep a pure host/solo domain with checked integer arithmetic, stable transaction and run IDs, revisioned read-only snapshots, versioned per-profile persistence and explicit migration from any adopted previous storage. The sample mutable cachedData exposes balance and unlocks to any caller. Validate schema, nonnegative balances, bounds, unique known IDs, null lists and defaults. The 500-coin bankroll is a testing example only. Consider durable career/run identity, casino stake and pending/settled outcome, consumed limb retry, purchase eligibility and owned vehicles/tools, and upgrade state; do not save only balance and unlocks. Commit related debit, outcome and grant together before publishing a success notification. Replay/reconnect must not duplicate rewards. Use local player preferences only for nonauthoritative settings; no client-controlled money or vehicle grants, no real-money gambling.
- HUD/signs: subscribe to the existing authoritative economy snapshot and committed domain events, not a new global static wallet. Separate local player's HUD from world-space casino/garage signs and resolve stable IDs to localized display names. The example updates a balance and unlock toast but has no coin-win-specific event, sign binder or completed crosshair hook. Use event identity to deduplicate toasts across reconnect and scene load; distinguish pending, failed, committed and restored state. Initialize on subscription, unsubscribe and clear stale singleton references, stop coroutines and reset hidden panels on disable, and handle multiple additive scenes/players. Clear interaction prompts when focus, input context, seat or target changes. Keep UI accessibility, readable values, keyboard/controller focus and scalable text.
- Feedback: use a presentation-only event bus fed by accepted gameplay events. Separate spatial world audio from local HUD sounds; avoid playing jackpot feedback twice via both spin completion and unlock toast. Maintain deterministic gameplay RNG independent of cosmetic randomness. Shared AudioSource pitch changes can affect overlapping sounds; use a bounded pool of emitters, mixer groups and configurable volume. Use actual particle duration or pooled lifecycle rather than arbitrary 3-second destruction; budget particle counts. Wheel ticks should use unwrapped angle/sector crossing with rate limits, including wraparound and multiple crossed pegs. Engine pitch needs a real engineSource reference, positive maxSpeed validation, smoothing and active/parked behavior; speed is a proxy, not true RPM. Use licensed original/free audio and VFX, record provenance and provide reduced motion/flash and volume options. Keep feedback separate from authoritative damage, attachment, payout or purchase actions.
- Troubleshooting checklist is a set of hypotheses, not proof of diagnoses. Verify the live Unity 6000.6.7f1 pin, package manifest, assembly references and installed Input System first. Do not downgrade Unity APIs or install AI Navigation without checking actual need and compatibility. Avoid putting the entire player on Ignore Raycast: it can break other gameplay queries; use targeted layer masks, self-filtering and host obstruction validation. Use the authenticated local player's camera rather than Camera.main for ownership, and preserve input/cursor state on all exits. Keep vehicle physics/following enabled as needed while disabling only unauthorized driver input; see sphere-motor lifecycle review. Validate prefab bindings in Editor and actual standalone builds, not just code or inspector assumptions.
- Acceptance: engine-free tests for save schema/migration, corrupt/partial writes, interrupted atomic replacement, disk failure, transaction replay and exact-once settlement; Unity tests for HUD initialization, subscription lifecycle, prompt clearing, scene transitions, audio/VFX deduplication and vehicle feedback; two-peer and reconnect tests for authoritative state and local presentation. Test Windows persistentDataPath isolation between standalone processes and profiles, and ensure save files are excluded from repository commits. No code or runtime tests executed in this intake; preserve active Studio/gameplay branches and $0 additional budget.
