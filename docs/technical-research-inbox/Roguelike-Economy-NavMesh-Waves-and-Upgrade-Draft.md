# Roguelike economy, NavMesh waves and three-card upgrade draft

Status: owner-supplied technical research, 2026-12-19. Inbox candidate only; not compiled or integrated. Related: [First-Person Roguelike Modular Tools and Run Progression](First-Person-Roguelike-Modular-Tools-and-Run-Progression.md), [Solo Perk Draft and Floor Transitions](Solo-Perk-Draft-and-Floor-Transitions.md), [Multiplayer Entity Authority](Multiplayer-Entity-Authority.md), [Casino Vehicle Rewards and Roguelike Architecture](Casino-Vehicle-Rewards-and-Roguelike-Architecture.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33), P06-M02-T01/T04/T05.

## Original pasted research

To finish wiring up your roguelike loop, add a persistent PlayerEconomy save layer, a NavMesh enemy spawner with wave tracking, and a 3-card upgrade draft between rooms so your temporary run scrap actually turns into casino coins, vehicle unlocks, and stronger tools.

1. Persistent Economy & Save Bridge (PlayerEconomy.cs)

Your earlier scripts called PlayerEconomy.SpendCoins and PlayerEconomy.AddCoins. This static manager backs them with PlayerPrefs and fires an event so your HUD/casino signs stay in sync.

```csharp
using System;
using UnityEngine;

public static class PlayerEconomy
{
    private const string CoinsKey = "Player_Coins";
    public static event Action<int> OnCoinsChanged;

    public static int Coins
    {
        get => PlayerPrefs.GetInt(CoinsKey, 500); // Starter bankroll for testing
        private set
        {
            PlayerPrefs.SetInt(CoinsKey, Mathf.Max(0, value));
            PlayerPrefs.Save();
            OnCoinsChanged?.Invoke(Coins);
        }
    }

    public static void AddCoins(int amount)
    {
        if (amount <= 0) return;
        Coins += amount;
    }

    public static bool SpendCoins(int amount)
    {
        if (amount <= 0) return true;
        if (Coins < amount) return false;
        Coins -= amount;
        return true;
    }
}
```

Use code with caution.

2. Enemy AI & NavMesh Wave Spawner

Put baked NavMeshSurface (or legacy Navigation) floors inside each modular room prefab, tag spawn empties as EnemySpawnPoint, and use these two scripts to drive combat and room clears.
EnemyNavAgent.cs (Attach to enemy prefab with NavMeshAgent + Collider):

```csharp
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public class EnemyNavAgent : MonoBehaviour, IDamageable
{
    public float maxHealth = 75f;
    public int scrapDrop = 25;
    public float attackRange = 2.2f;
    public float attackDamage = 10f;
    public float attackCooldown = 1.2f;

    private NavMeshAgent agent;
    private Transform player;
    private RoomWaveTracker ownerRoom;
    private float health;
    private float nextAttackTime;

    public void Initialize(RoomWaveTracker room, Transform target)
    {
        ownerRoom = room;
        player = target;
        health = maxHealth;
        agent = GetComponent<NavMeshAgent>();
    }

    void Update()
    {
        if (player == null || agent == null || !agent.isOnNavMesh) return;

        float dist = Vector3.Distance(transform.position, player.position);
        if (dist > attackRange)
        {
            agent.isStopped = false;
            agent.SetDestination(player.position);
        }
        else
        {
            agent.isStopped = true;
            if (Time.time >= nextAttackTime)
            {
                nextAttackTime = Time.time + attackCooldown;
                // Hook into your player health script here
                Debug.Log($"Enemy hit player for {attackDamage}");
            }
        }
    }

    public void TakeDamage(float amount)
    {
        health -= amount;
        if (health <= 0f)
        {
            ownerRoom?.NotifyEnemyKilled(scrapDrop);
            Destroy(gameObject);
        }
    }
}
```

Use code with caution.
RoomWaveTracker.cs (Attach to each room prefab root):

```csharp
using System.Collections.Generic;
using UnityEngine;

public class RoomWaveTracker : MonoBehaviour
{
    public List<GameObject> enemyPrefabs;
    public List<Transform> spawnPoints;
    public int baseEnemiesPerRoom = 4;

    private RoguelikeRunManager runManager;
    private int aliveCount;
    private int totalScrapInRoom;

    public void StartWave(RoguelikeRunManager manager, int stageNumber, Transform player)
    {
        runManager = manager;
        int count = baseEnemiesPerRoom + (stageNumber - 1) * 2;
        aliveCount = count;
        totalScrapInRoom = 0;

        for (int i = 0; i < count; i++)
        {
            Transform point = spawnPoints[i % spawnPoints.Count];
            GameObject prefab = enemyPrefabs[Random.Range(0, enemyPrefabs.Count)];
            GameObject enemyObj = Instantiate(prefab, point.position, point.rotation);

            if (enemyObj.TryGetComponent(out EnemyNavAgent ai))
                ai.Initialize(this, player);
        }
    }

    public void NotifyEnemyKilled(int scrap)
    {
        totalScrapInRoom += scrap;
        aliveCount--;

        if (aliveCount <= 0)
            runManager?.OnStageCleared(totalScrapInRoom);
    }
}
```

Use code with caution.

3. Between-Room Upgrade Draft (1 of 3 Cards)

When a room clears, pause first-person look/movement, unlock the cursor, and let the player pick one temporary RunUpgrade before spawning the next stage.
RunUpgrade.cs (ScriptableObject):

```csharp
using UnityEngine;

public enum UpgradeStat { DamagePercent, FireRatePercent, MaxHealthFlat }

[CreateAssetMenu(fileName = "NewUpgrade", menuName = "Roguelike/Run Upgrade")]
public class RunUpgrade : ScriptableObject
{
    public string title;
    [TextArea] public string description;
    public UpgradeStat stat;
    public float value = 0.15f;
}
```

Use code with caution.
UpgradeDraftUI.cs (Attach to a Canvas panel in Roguelike_Scene):

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class UpgradeDraftUI : MonoBehaviour
{
    public GameObject panelRoot;
    public List<RunUpgrade> upgradePool;
    public Button[] cardButtons;           // Assign 3 UI Buttons
    public Text[] cardLabels;              // Or TMP_Text if using TextMeshPro

    private Action<RunUpgrade> onPicked;
    private readonly List<RunUpgrade> currentChoices = new List<RunUpgrade>();

    public void OpenDraft(Action<RunUpgrade> callback)
    {
        onPicked = callback;
        currentChoices.Clear();

        List<RunUpgrade> copy = new List<RunUpgrade>(upgradePool);
        for (int i = 0; i < cardButtons.Length && copy.Count > 0; i++)
        {
            int idx = UnityEngine.Random.Range(0, copy.Count);
            RunUpgrade pick = copy[idx];
            copy.RemoveAt(idx);
            currentChoices.Add(pick);

            if (i < cardLabels.Length && cardLabels[i] != null)
                cardLabels[i].text = $"{pick.title}\n{pick.description}";

            int captured = i;
            cardButtons[i].onClick.RemoveAllListeners();
            cardButtons[i].onClick.AddListener(() => SelectChoice(captured));
        }

        Cursor.lockState = CursorLockMode.None;
        Cursor.visible = true;
        Time.timeScale = 0f;
        panelRoot.SetActive(true);
    }

    private void SelectChoice(int index)
    {
        RunUpgrade chosen = currentChoices[index];
        panelRoot.SetActive(false);
        Time.timeScale = 1f;
        Cursor.lockState = CursorLockMode.Locked;
        Cursor.visible = false;

        onPicked?.Invoke(chosen);
    }
}
```

Use code with caution.

4. Wiring It Into RoguelikeRunManager

Add these fields and update LoadNextStage / OnStageCleared in your existing RoguelikeRunManager.cs:
• Assign public Transform playerTransform; and public UpgradeDraftUI draftUI;
• In LoadNextStage(), after instantiating currentRoom, call:
if (currentRoom.TryGetComponent(out RoomWaveTracker tracker)) tracker.StartWave(this, currentStage, playerTransform);
• In OnStageCleared(int scrapEarned):
    1. Add temporaryRunScrap += scrapEarned;
    2. Check currentStage == stageMilestone for your milestoneVehicleOrTool unlock.
    3. Call draftUI.OpenDraft(upgrade => { ApplyUpgrade(upgrade); LoadNextStage(); });
• In ApplyUpgrade(RunUpgrade upgrade):
    • UpgradeStat.DamagePercent -> playerTools.runDamageMultiplier += upgrade.value;
    • UpgradeStat.FireRatePercent -> clamp/reduce your tool's cooldown multiplier in ToolController.
    • UpgradeStat.MaxHealthFlat -> add upgrade.value to your player health component.
If you want to harden this for playtesting or

## Integration and review notes (separate from supplied source)

- Source ends mid-sentence; no continuation inferred. Preserve all five scripts and the wiring instructions as research, not an implementation claim.
- Economy: integrate #31's existing host-owned shift settlement and the D-017 career ledger rather than adding a second independent PlayerEconomy. PlayerPrefs and a static event are suitable for disposable local UI tests, not authoritative multiplayer balances. The 500-coin starter bankroll is explicitly a test value. Reject nonpositive spends rather than reporting successful payment, check overflow before addition, use stable transaction IDs and atomic versioned save records, distinguish run scrap from durable currency, and publish read-only balance snapshots/events. Initialize HUD on subscription and unsubscribe on disposal. Do not let reconnect or repeated stage callbacks award duplicate credits. Death/extraction conversions and milestone unlocks remain unapproved balancing proposals; no vehicle grant may bypass the mandatory casino win and purchase.
- EnemyNavAgent: attack currently only writes a log, not health damage. Use existing authoritative player health and injury contracts; validate damage and attack range/obstruction, cooldown, finite values and target eligibility. A death latch/stable entity ID must prevent repeat kill callbacks before deferred Destroy. Handle initialization failures, disconnected or dead targets, path failures, enemy despawn and scene cleanup. Reuse existing patrol/sound-response work where compatible instead of assuming a new combat-only AI stack. Use bounded path refresh rates and enemy budgets; verify the pinned Unity 6000.6.7f1 navigation package and runtime support before adoption.
- RoomWaveTracker: validate nonempty spawn points and enemy catalogs, navmesh placement/agent type, room identity, safe spawn clearance, required components and bounded stage count. Count actual successfully registered enemies rather than requested spawns; a missing component/off-mesh spawn must not softlock the run. Track unique live enemy IDs and accept each death once. Guard StartWave and completion by run/stage/revision and clean up spawned actors explicitly. The linear +2 enemies per room is a tuning example, not the endless difficulty model. Use existing seeded encounter streams and validated facility manifests, including doors, stairs, localized destruction and navigation updates. Engineering objectives, extraction and hazards can drive stage completion; clearing every enemy must not become the universal requirement.
- Upgrade draft: use immutable, uniquely identified upgrade definitions and a host/solo-owned run-scoped selection record. Draw up to three eligible distinct choices using a versioned seeded stream, persist the offered IDs, and accept only one valid selection per draft ID. Prevent rerolls on reopen/reconnect, stale button listeners, repeat callbacks and out-of-range choices. Disable unused buttons when the pool has fewer than three options; handle empty pools with an explicit skip/fallback. Reset all temporary modifiers on a new run; clamp damage, fire-rate and health effects and define units/stacking. Include engineering efficiency, mobility, carrying, repair, environmental resistance and other noncombat perks as candidates, not only damage buffs.
- Critical multiplayer pause issue: Time.timeScale = 0 on the host freezes its simulation. Never globally pause a live cooperative session for one player's upgrade draft. Use an explicit safe intermission phase, local input/camera/cursor gating, and an agreed host timeout/default/voting policy. For offline solo only, use the existing pause service and restore previous state (not blindly timeScale = 1). Restore input and cursor on choice, cancellation, scene exit, disconnect or destroyed UI; test controller/keyboard navigation and accessible card text.
- Run progression: validate and persist a single stage-complete transaction, transition to intermission, settle the selected upgrade, then load the next valid stage. Bind pending selections and reward records to the run identity; prevent duplicate stage transitions and grants. Use current scene/session adapters and the existing procedural generation, not a separate unvalidated random room generator. D-017 remains authoritative.
- Acceptance: engine-free tests for ledger and overflow, duplicate settlement/kill/clear, missing or invalid spawns, empty/short upgrade pools, stale/repeated picks, deterministic drafts and run reset; Unity tests for connected navigation, actual health changes, spawned enemy cleanup, pause recovery, camera/cursor behavior and end-to-end stage transitions; multiplayer tests for host simulation during draft, late join, reconnect and contention. Record exact SHA and platform; no claims of executed tests here. No purchases or active gameplay/Studio changes; $0 additional budget.
