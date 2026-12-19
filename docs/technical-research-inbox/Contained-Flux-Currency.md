# Contained Flux currency
Owner-supplied candidate gameplay research; condensed, uncompiled and untested.

## Design
Reward energy successfully contained through engineering rather than arbitrary scrap. Leaking pipes lose potential currency; fast repairs preserve value. Shared unbanked shift earnings transfer to bank on successful extraction; squad wipe forfeits unbanked earnings. Spend banked Flux on tools and cosmetics between shifts.

## FluxCurrencyManager.cs
Persistent NGO NetworkBehaviour singleton; Awake rejects duplicates and calls DontDestroyOnLoad. NetworkVariable<int> totalBankedFlux=0, currentShiftFlux=0. ServerHarvestPipeFlux adds nonnegative harvested amount; ServerBankShiftFlux transfers shift balance and zeros it; ServerWipeShiftFlux zeros shift balance; ServerTrySpendFlux checks server and available balance then deducts cost.

## NetworkFluxPipe.cs additions
maxContainedFlux=100, fluxLeakRate=8 units/s, remainingFlux initialized on network spawn, isSealed=false. Server drains remainingFlux by leakRate*looseRatio*deltaTime while loose, unruptured and unsealed, clamped at zero. ServerOnBoltSecured increments secured count; once total reached marks sealed, rounds remainingFlux and credits shift balance. Intended to include valve closure as well as bolt tightening.

## LobbyFluxShop.cs
NGO NetworkBehaviour; ShopItem struct itemName, fluxCost, networkItemPrefab; catalog, deliveryDropPoint, TMP fluxBalanceText. Display BANKED FLUX: balance F. UI calls RequestPurchaseServerRpc(index), RequireOwnership=false; validate index, spend through manager, instantiate registered item at delivery pose and Spawn(true). Candidate products: high-torque impact drill, magnetic socket belt, hardhat cosmetic.

## Review notes
- Reconcile with earlier shared credits and structural integrity rewards; this is a candidate economy revision, not an approved replacement. Decide whether Flux is conserved physical resource or separate accounting credit; avoid double counting energy needed by dampers and medicine.
- Use unique pipe/shift IDs and idempotent harvest/bank transactions. Derive seal state from bolts and valves; handle rupture, reopening, repair and residual energy explicitly.
- Reject negative costs, overflow, invalid prefabs, unauthorized purchases and wrong phase; atomic spending with rollback on spawn failure. Validate delivery clearance.
- DontDestroyOnLoad alone does not guarantee NGO session persistence or durable saves across application restarts. Integrate existing session/round lifecycle, host departure and save policy.
- Define extraction eligibility, partial squad survival, failure and reset rules. Award once per authoritative round outcome. Replicate balances and purchase feedback for late joiners.
- Test leak accounting, duplicate repair callbacks, extraction/wipe, concurrent purchases, scene transitions and reconnect. Full scripts not archived verbatim; interfaces, parameters and behavior preserved. No production changes or tests.
