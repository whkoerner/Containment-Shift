# 3D casino prototype — weighted rewards, prize wheel and interaction

Status: owner-supplied technical research, 2026-12-19. Preserved as an inbox candidate; not compiled or adopted. Related: [Casino-Vehicle-Rewards-and-Roguelike-Architecture.md](Casino-Vehicle-Rewards-and-Roguelike-Architecture.md), [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33), P06-M02-T02.

## Original pasted research

To build a 3D casino in Unity, start with a Prize Wheel or 3D Slot Machine driven by a weighted ScriptableObject reward pool, which lets you easily drop in vehicles, tools, and currency as prizes.
Here is the step-by-step architecture and C# code to get a working 3D casino prototype running quickly.

Step 1: Create the Reward Data (ScriptableObject)

This asset lets you define prizes (like currency or a specific vehicle) in the Unity Inspector without touching code later.
Create a script named CasinoReward.cs:

```csharp
using UnityEngine;

public enum RewardType { Currency, Vehicle, Tool }

[CreateAssetMenu(fileName = "NewReward", menuName = "Casino/Reward")]
public class CasinoReward : ScriptableObject
{
    public string rewardName;
    public RewardType type;
    public int currencyAmount;       // Used if type == Currency
    public string unlockID;          // Used if type == Vehicle or Tool
    
    [Range(1, 100)]
    public int dropWeight = 50;      // Higher = more common
}
```

Use code with caution.
• In Unity: Right-click in your Project window -> Create > Casino > Reward to make a few test prizes (e.g., 100 Coins with weight 70, and Sports Car with weight 5).

Step 2: Build the Weighted RNG & Payout Manager

This script handles the math, deducts the player's bet, picks the winning reward immediately, and triggers your 3D animation.
Create a script named CasinoMachine.cs:

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;

public class CasinoMachine : MonoBehaviour
{
    [Header("Settings")]
    public int costPerPlay = 100;
    public List<CasinoReward> prizePool;

    [Header("Events")]
    public UnityEvent<CasinoReward> onSpinStarted;
    public UnityEvent<CasinoReward> onRewardWon;

    private bool isSpinning = false;

    // Hook this up to a 3D button trigger or UI button
    public void PlayMachine()
    {
        if (isSpinning) return;

        // 1. Check & deduct player currency (replace with your currency script)
        if (!PlayerEconomy.SpendCoins(costPerPlay)) 
        {
            Debug.Log("Not enough coins!");
            return;
        }

        isSpinning = true;

        // 2. Determine winner immediately using weights
        CasinoReward chosenReward = GetWeightedReward();

        // 3. Tell the 3D visuals to animate toward this prize
        onSpinStarted?.Invoke(chosenReward);
    }

    // Call this from your animation/wheel script when the 3D spin finishes
    public void FinishSpin(CasinoReward wonReward)
    {
        isSpinning = false;
        GrantReward(wonReward);
        onRewardWon?.Invoke(wonReward);
    }

    private CasinoReward GetWeightedReward()
    {
        int totalWeight = 0;
        foreach (var item in prizePool)
            totalWeight += item.dropWeight;

        int randomValue = Random.Range(0, totalWeight);
        int currentSum = 0;

        foreach (var item in prizePool)
        {
            currentSum += item.dropWeight;
            if (randomValue < currentSum)
                return item;
        }

        return prizePool[0];
    }

    private void GrantReward(CasinoReward reward)
    {
        switch (reward.type)
        {
            case RewardType.Currency:
                PlayerEconomy.AddCoins(reward.currencyAmount);
                break;
            case RewardType.Vehicle:
            case RewardType.Tool:
                UnlockManager.UnlockItem(reward.unlockID);
                break;
        }
        Debug.Log($"Player won: {reward.rewardName}");
    }
}
```

Use code with caution.

Step 3: Connect the 3D Visuals (Prize Wheel Example)

A 3D Prize Wheel is the easiest visual to build first because you only need to rotate one cylinder on its local axis:
1. 3D Setup: Place a cylinder (your wheel) on a stand. Divide the texture into equal slices (e.g., 8 slices = 45 degrees per slice). Assign 1 CasinoReward to each slice in your prizePool list.
2. Rotation Math: When onSpinStarted fires with chosenReward, find its index i in prizePool. Multiply i * (360f / prizePool.Count) to get the target angle, add 360f * 5 (for 5 full spins), and smoothly interpolate (Mathf.Lerp or DOTween) the wheel's rotation over 3 seconds.
3. Payout: Once the rotation finishes, call casinoMachine.FinishSpin(chosenReward) so the player gets their coins or vehicle right as the wheel stops.

Step 4: Player Interaction in 3D

• Third-Person / First-Person: Add a BoxCollider (set to Is Trigger) in front of the machine. When the player enters the trigger and presses your interact key (e.g., E), call casinoMachine.PlayMachine().
• Top-Down / Mouse Click: Add a collider to the machine's lever or button and call PlayMachine() inside OnMouseDown()

## Integration and review notes (separate from supplied source)

- Useful starting point for data-driven reward definitions and visual separation. The supplied code is a prototype, with unresolved PlayerEconomy and UnlockManager references; no compilation or runtime evidence.
- D-017 remains authoritative: the vehicle finale requires an all-in stake and a win before purchase, with a genuine loss path and one optional limb-sacrifice retry. The fixed-cost always-rewarding prize pool here does not implement that. Vehicle reward should represent eligibility to buy in the finale, not a direct bypass unlock. Tool/currency prizes may be evaluated separately as optional game ideas.
- Critical integrity defect: public FinishSpin accepts an arbitrary reward and may grant repeatedly even without a pending spin. Store the host-selected outcome in a revisioned transaction; validate identity, funds and eligibility; reserve stake, persist outcome and settle once. The animation only displays that outcome and cannot select or grant it. Handle scene exit, interruption and reconnect without duplicate debit/grant or reroll.
- Validate null/empty prize pools, null entries, positive weights, bounded total weights, valid unique stable IDs and reward parameters before charging. Inject deterministic RNG in tests rather than using Unity global Random as the authoritative domain. Separate casino RNG from public facility seeds.
- Equal visual sectors suggest equal odds; use appropriately proportional sectors or explicitly disclose unequal probabilities. Account for pointer angle, wheel starting rotation, sector center and direction; verify each outcome lands on its intended sector. If using variable outcomes, animate an already committed result. No real-money wagers or cash-out.
- Reuse existing host-owned NGO interaction/ledger, with solo using the same domain rules; validate proximity, sender and revision rather than trusting local trigger calls. ScriptableObjects hold definitions, durable state holds balances/unlock IDs. Test insufficient funds, empty/invalid pools, repeated clicks, duplicate completion, competing players, interruption, win/loss/retry and visual mapping.
- Use built-in Unity interpolation initially; DOTween is optional pending verification of free commercial terms and integration need. No additional spending. Use graybox cylinders before ordering original or freely licensed casino art from Studio.
- Preserve current career, procedural generation and Studio branches; no code or roadmap changes by this research intake.
