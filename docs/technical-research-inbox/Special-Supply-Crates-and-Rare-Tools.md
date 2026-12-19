# Special supply crates and rare utility tools
Owner-supplied candidate research; condensed, uncompiled and untested. In-game rewards only, no real-money randomized purchases.

## Crate-exclusive items
- Universal Omni-Socket (rare): fits 10/14/18mm bolts without mismatch jams; resists mild earthquake detachment; breaks after two complete pipe seals.
- Whisper-Drive Silenced Drill (epic): normal drilling speed, zero gameplay noise radius.
- Flux Stun Flare / Capacitor Grenade (uncommon): four-second entity stun, loud event attracts other entities.
- Magnetic Socket Retriever (uncommon): retrieves dropped sockets within 10m.
- Unstable Flux trap: proposed 15% probability, glowing canister, two-second hiss warning, localized earthquake and socket detachment.
- Crates encourage optional exploration; flickering hazard light or padlock provides visual clue.

## SpecialSupplyCrate.cs
NGO NetworkBehaviour; WeightedLoot struct itemName, networkItemPrefab, dropWeight (1–100), isHazardTrap. References crateLidPivot, itemSpawnPoint, rareGlowLight and lootTable. NetworkVariable<bool> isOpened=false. OnNetworkSpawn disables glow and subscribes to opened state, sets lid rotation Euler(-110,0,0) on opening. RequestOpenSpecialCrateServerRpc (RequireOwnership=false) guards opened/empty table, marks opened, rolls weighted entry, instantiates registered prefab at spawn point, Spawn(true), applies impulse (up+Random.insideUnitSphere*.25)*4. Feedback ClientRpc emits noise radius 22m priority 2; red glow for trap, gold for weight<=10, cyan otherwise. Weighted roll sums weights, draws integer in [0,total), selects first cumulative interval containing roll.
Suggested weights: common sockets 50 each, flare/retriever 20 each, trap 15, silent drill 5.

## OmniSocketItem.cs
MonoBehaviour maxUses=2. Proposed PipeBolt compatibility check accepts OMNI wildcard in addition to matching socket size.

## Review notes
- Weight 15 is not automatically 15% probability; normalize against total table weight. Explicit rarity metadata should not be inferred from weight. Validate table entries and use isolated server RNG.
- Trap flag only changes feedback color; actual trap, warning timer, opening duration, tool validation and special item behavior remain unimplemented.
- Emit gameplay sound on server, not ClientRpc. Persist opened state and relevant feedback for late joiners; unsubscribe callbacks.
- Validate requester, range, equipped tool and opening progress; make opening and spawning atomic. Integrate existing crate system rather than duplicate it.
- OmniSocket maxUses is only a field; track remaining uses per physical item, decrement once per unique completed pipe, replicate durability and preserve state through detachment. Validate earthquake immunity policy.
- Magnetic retrieval must respect ownership, obstacles, inventory capacity and authoritative physics. Silent drill and flare require balance and integration with hearing/stun systems.
- Candidate Studio assets: rare socket variants, silenced drill, magnetic retriever, flare, trapped crate, glow and warning effect anchors.
- Test distribution, concurrent opening, late join, durability, traps and mission solvability. No production changes or tests; full scripts not archived verbatim.
