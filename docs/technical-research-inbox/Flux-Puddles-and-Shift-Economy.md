# Flux puddles and between-shift economy
Owner-supplied fictional gameplay research; condensed, uncompiled and untested.

## ChronoFluxHazardPuddle.cs
NGO NetworkBehaviour spawned beneath burst PipeNode. sourcePipe, slowMovementMultiplier=.45, puddleRadius=2.6m, mutatedCorpseEntityPrefab, corpseMutationSeconds=12, mutationBurstVfx, puddleAudio, timeWarpHumClip, corpseMutateScreechClip. Dictionary<ulong,float> corpse soak timers and HashSet<ulong> mutated corpses.
- Server Update despawns puddle when source pipe repaired; otherwise scans ConnectedClientsList, resolves MultiplayerPlayerRagdoll, uses dead hips position or living player root. Within radius, dead unmutated players accumulate soak time; outside or ineligible resets timer.
- At 12s mark victim ID mutated, instantiate networked entity at corpse position+up*.2 and Spawn(true); if CuteToHorrorCatController exists force horror form. Broadcast mutation particles and screech.
- Proposed living-player effect: local chrono-stasis flag, movement multiplier .45 and voice/audio pitch .65. Intended rescue deadline: drag body out before mutation; anomaly may wear teammate suit.

## ShiftUpgradeTerminal.cs
World-space terminal in extraction pod. NetworkVariable<int> sharedCredits=100, batteryUpgradeLevel=0, radarUpgradeLevel=0. Delivery drop point, registered network prefabs, TMP credits/status text, success/denied audio.
- Gear costs: hydraulic strut 40, flux injector 55, stasis grenade 65. UI buttons call PurchaseItemServerRpc(itemId), RequireOwnership=false. Resolve prefab/cost, check credits, deduct, instantiate at chute or terminal+up, Spawn(true), broadcast result.
- Upgrades: battery 80, radar 90. PurchaseUpgradeServerRpc(upgradeId), RequireOwnership=false, checks and deducts credits, increments level, broadcasts team upgrades and status.
- ApplyTeamUpgradesClientRpc: PlayerToolController.maxBattery=100+35*batLevel; radarRange=22+8*radLevel; HandheldRadarDisplay.maxScanRadius same radar formula.
- Update displays COMPANY CREDITS; purchase result displays green/red status and audio.
- Proposed successful-shift reward: 60 + aliveCount*20 + rounded remaining structural integrity. Reward engineering preservation and cooperative survival.

## Review notes (not tested)
- Puddle sample does not implement living slow, voice pitch, automatic spawn or gradual drying. Apply authoritative per-actor modifiers with overlap tracking and cleanup, not repeated multiplication or global time scale.
- Mutation spawns a new monster but does not consume/transform original corpse or change revival eligibility. Define explicit corpse lifecycle, rescue counterplay, player spectating and persistent identity. Reserve mutation globally per death instance across overlapping puddles; handle revival, disconnect and round reset. Validate spawn clearance, director threat caps and initialization before network spawn.
- Mutation VFX position argument unused; place effects at validated epicenter. Use bounded scans and local presentation; voice effects must respect voice provider and consent.
- Validate terminal requester, proximity, between-shift phase, item/upgrade IDs, cost, caps and delivery clearance. Invalid IDs currently select fallback products. Make purchases atomic with rollback on spawn failure; deduplicate requests.
- Upgrade ClientRpc does not reliably update dedicated server or late joiners. Derive authoritative tool stats from replicated levels on spawn/change, define battery refill policy and persist economy across scenes through existing round/session contracts.
- Award credits once per completed successful shift; normalize integrity bonus, define survivor eligibility, failure policy and progression caps. Balance economy against mission difficulty.
- Integrate existing flux, ragdoll, AI director, inventory, tool and round systems. Test overlapping puddles, rescue deadline, repair cleanup, simultaneous purchases, insufficient credits, late join, dedicated server and repeated shifts.
- Full scripts not archived verbatim; interfaces, parameters, behavior and design preserved. No production changes or tests.
