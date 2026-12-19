# Casino, vehicle rewards and roguelike architecture

Status: owner-supplied technical research, received 2026-12-19. Inbox candidate, not production code or an approved implementation contract.

Related owner direction: [D-017 / PR #33](https://github.com/whkoerner/Containment-Shift/pull/33), [career/casino design supplement](https://github.com/whkoerner/Containment-Shift/blob/ceb187aa178208221ab19d53c94771a5c0b5a874/docs/design/CAREER_CASINO_ROGUELIKE.md), planned P06-M02-T01–T05. Related inbox notes: [Solo Containment Roguelike](Solo-Containment-Roguelike.md), [Persistent Cosmetics and Blueprints](Persistent-Cosmetics-and-Blueprints.md), [Game Loop and Scene Orchestration](Game-Loop-and-Scene-Orchestration.md), [Contained Flux Currency](Contained-Flux-Currency.md).

## Original pasted research (preserved)

add a casino, vehicle rewards, and roguelike modes to your Unity game without your codebase turning into tangled spaghetti, build them as independent, modular systems connected by a shared currency/unlock manager and ScriptableObjects.
Here is how to architect and implement each system cleanly in Unity:

1. The Foundation: Shared Economy & Unlock Manager

Before building the three features, set up a central hub so they can talk to each other safely:
• Currency & Inventory Manager: A persistent singleton or ScriptableObject asset that tracks player money/tokens and unlocked items.
• Data-Driven Rewards (ScriptableObjects): Create a RewardItem ScriptableObject class. Both your casino prize pool and your roguelike end-of-run rewards can reference these exact same assets.

2. Casino Mini-Games (RNG & Weighted Tables)

Whether you are making slot machines, roulette, or card games, treat the casino as a UI/animation layer sitting on top of a math script:
• Weighted Loot Tables: Don't hardcode odds. Create a list of rewards where each item has a "weight" (e.g., Common = 70, Rare = 25, Vehicle = 5). Sum the weights, pick a random number with Random.Range(0, totalWeight), and loop through to find the winner.
• Decouple Logic from Visuals: Calculate the spin or card result immediately in code when the player presses "Play," then trigger your 3D wheel spin or slot animations to land on that predetermined result.
• Legal/Storefront Note: If you plan to publish on Steam, mobile, or consoles, avoid letting players buy casino currency with real-world money, and avoid letting them cash out winnings, as this triggers strict gambling laws and high age ratings (like PEGI 18 / ESRB Adults Only).

3. Vehicle Rewards (Garage & Spawning System)

To reward vehicles from the casino or roguelike runs, separate the vehicle data from the drivable 3D prefab:
• Vehicle ScriptableObject: Store the vehicle's ID, display name, thumbnail icon, unlock status (bool isUnlocked), and a reference to its drivable Unity Prefab.
• Garage / Spawner Script: When the player wins a vehicle, set isUnlocked = true in your save file (JSON or PlayerPrefs). In your main world or hub, a Garage UI reads all ScriptableObjects where isUnlocked == true and instantiates the chosen vehicle prefab at a designated spawn point.
• Physics: Use Unity's built-in WheelCollider components for basic driving, or grab a lightweight arcade vehicle controller script if you want drifting and snappy handling without spending weeks tuning suspension math.

4. Roguelike Mode (Scene Isolation & Run State)

Keep your roguelike mode completely isolated from your main game's save state until the run ends:
• Separate Scene & Game Loop: Load a dedicated Roguelike_Scene using SceneManager.LoadScene. Use a temporary RunManager script to track current floor/wave, temporary buffs, and temporary run currency.
• Modular Rooms or Waves: Build room chunks or enemy wave configurations as separate Prefabs. At the start of each stage, randomly pick from a list of valid prefabs and instantiate them.
• Meta-Progression Bridge: When the player dies or beats the boss, convert a percentage of their temporary run score/currency into permanent currency, pass any earned RewardItem unlocks to your main Save Manager, and load back into your main hub scene.

Recommended Order of Attack

1. Build the Save & Unlock System first so you can test unlocking items with a simple debug button.
2. Build the Vehicle Spawner next so you have an exciting reward ready to test.
3. Build the Casino third (it's usually faster to prototype than a full roguelike loop).
4. Build the Roguelike Mode last, plugging your existing combat/movement mechanics into a wave or room generator.
If

## Intake notes (added separately, not part of original)

- Source ends with an incomplete "If"; no continuation inferred.
- Reuse the existing host-owned shift ledger/settlement (#31) and D-008 authority. Use ScriptableObjects for immutable definitions; persist unlock IDs, balances and run state in versioned save records rather than mutating shared definition assets. PlayerPrefs is not a trustworthy multiplayer economy.
- Separate authoritative casino settlement from visual animation. Use injected deterministic RNG for tests, separate outcome RNG from facility seeds, and persist transaction/outcome before animation. Use each game's actual disclosed rules; generic weighted reward tables are a candidate for slots or reward pools, not a replacement for roulette/card rules.
- The owner requires a casino win before vehicle purchase and one optional limb-sacrifice retry on loss. The pasted reward-pool examples and proposed run-to-permanent conversion do not supersede that rule. Meta-progression remains optional pending approval.
- Use existing validated manifest generation and NGO session/scene lifecycle rather than a second independent world generator or multiplayer stack. Scene isolation can be achieved through state boundaries without necessarily forcing separate scenes. Only explicitly allowed run rewards transfer at settlement, at most once.
- WheelCollider or a verified free, commercially permitted controller is a prototype candidate, not a dependency decision. Preserve the $0 additional budget.
- Storefront and age-rating statements in the pasted source are unverified and depend on jurisdiction/platform and the nature of simulated gambling. No real-money stakes or cash-out; verify current applicable ratings and storefront policies before shipping.
- Keep the canonical roadmap/PR #33 as the implementation authority. Suggested build order can inform a garage graybox alongside the ledger, but no feature is marked implemented or assigned by this intake.
