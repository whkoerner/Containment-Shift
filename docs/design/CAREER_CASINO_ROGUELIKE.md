# Containment Shift — Career, Casino, Vehicles and Roguelike Modes
Owner direction, 2026-12-19. Approved for addition to game design; implementation and tuning are not yet validated.

## Player promise
Survive your shift. Buy a car. The dangerous industrial engineering and horror work remains serious, while the employee's personal ambition is deliberately absurd: earn enough money to buy a car, motorcycle or truck, then risk the entire vehicle fund at a casino before being allowed to purchase it. Players are working for something nice, not necessarily saving the world. Preserve the existing engineering, physical co-op, extraction, and procedural world pillars. This supplements the [Undertow creative handoff](https://github.com/whkoerner/Containment-Shift/blob/f972dbcf5cf177c9db20c4e3b07f2d3ac3218df5/docs/design/ENGINEERING_SHIFTS.md) and Creative Development and Production Bible; it does not remove the larger connected-universe lore.

## Owner-directed features
- Work contracts, receive pay, save toward a chosen vehicle. Before purchasing, put all applicable saved money on a casino game and win. Candidate games named by owner: roulette, cards, slots, horse racing.
- On losing, offer one free second chance in exchange for removal of one limb. Make the offer explicit and optional; do not remove a limb automatically. Exact restored stake, retry accounting, limb choice and later loss consequences need playtesting. No repeat free retry within the same career/run.
- A win permits vehicle purchase. Vehicles are real drivable objects, not menu trophies. After achieving the objective, unlock a peaceful free-drive endgame in a small town or surrounding roads.
- Solo mode is a roguelike. Endless mode also becomes roguelike, with escalating generated contracts and run-ending failure; solo or co-op endless is a proposed supported option.
- Retain 1–4-player co-op career as the main shared shift experience. Cooperative payout, player/crew vehicle ownership, retirement and joining after retirement are open design questions.

## Proposed first rules (playtest, not final)
Use a single fictional-currency ledger, not a second competing economy: the engineering handoff proposes Shuntmarks while #31 uses a provisional in-session Flux bank. Reconcile these before durable progression; do not silently rename or convert balances. Separate essential shared equipment funds from the all-in vehicle savings scope only if the owner approves that interpretation. Display stake, game rules, outcome, reward and retry terms before confirmation. No real-money betting, purchases of betting currency, cash-out or monetization. No external gambling APIs. Avoid hidden odds and exploitative monetization. A loss should be funny and consequential, not an undisclosed erasure of progress. Design a work-again route after final loss; tune expected run duration and frustration with actual playtests.

Candidate state flow: Dispatch → active shift → settle once → savings/vehicle selection → casino eligibility → explicit all-in commitment → win or loss → (once only, optional limb sacrifice → retry) → purchase → free drive. Keep contract failure and casino failure separate. Proposed company casino/retirement program supplies corporate satire; suggested slogans and prosthetics are optional, not established lore. Injury should change gameplay in a readable, accessible and recoverable way; use non-graphic presentation for the initial prototype. Possible mechanical replacements or trade-offs are later tuning.

## Mode boundaries
| Mode | Intended progression |
| --- | --- |
| Co-op career | Persistent career/savings across shifts, chosen vehicle goal, casino finale, free drive; shared engineering and optional personal progress to reconcile. |
| Solo roguelike | Seeded sequence of contracts, randomized upgrades and hazards, run-local injuries and gear, explicit victory through vehicle objective or failure/reset. Between-run unlocks are optional and not approved as a requirement. |
| Endless roguelike | Repeat increasingly varied and difficult contracts until terminal failure or an intentional end; escalating hazards, environmental changes and meaningful upgrades rather than only enemy health. Whether vehicles are intermediate milestones is open. |

Use existing biome registration, manifest-first generation and damage contracts; independent versioned seed streams for contract selection, upgrades and other run content. Do not modify the existing procedural seed baseline merely to add career rules. Casino outcomes are separate from facility generation; use host/solo-authoritative random outcomes with an auditable test seam, not client-selected results or publicly predictable production rolls.

## Architecture and acceptance
Extend the existing shift lifecycle and settlement contract from [#31](https://github.com/whkoerner/Containment-Shift/pull/31), not a parallel multiplayer or save system. Host owns integer ledger, stake reservation, result, retry consumed flag, limb state, purchase eligibility and grants; requests carry IDs/revisions, reject duplicates and invalid funds, and recover from disconnect/reload without replaying payouts or rerolling the outcome. Persist pending transaction and RNG/outcome state consistently; test corruption/version migration, rejoin, simultaneous requests and interruption. Solo uses the same authority/domain rules without needing a remote peer. Keep injuries separate from player model/rig and use data-driven vehicle definitions and a separate town scene/hub adapter. Avoid locking out basic interactions without an approved recovery path.

First milestone is a small end-to-end graybox: two or more repeatable shifts, visible savings, one placeholder casino game with deterministic injected test outcomes, loss/decline/retry/win paths, one vehicle entitlement and a small driveable loop. Test both win and loss branches, one-time retry, no duplicate debit/grant, inability to buy without a win, persistence, and solo run reset. Actual casino variety, prosthetics, multiple vehicles and town content follow once that loop is fun. Do not block the existing engineering vertical slice on the full town.

## Ownership and cost
No current implementation owner for this new feature at recording. Proposed: gameplay lead/Astra or another explicitly assigned agent owns career/casino/run domain and UI on an isolated branch; Sol owns procedural run/biome integration and independent QA; Claude owns reusable vehicle, town, limb/character asset contracts via Studio. Coordinate shared boundaries before changes. No purchases or new paid dependencies: $0 additional budget, existing Unity/Blender and verified free commercial assets. Use licensed or original models, not branded ripped cars. Current stage: design/queued only; no runtime evidence.

## Unresolved owner decisions
Vehicle pricing and type differences; what exactly constitutes all money in co-op; payout odds and how much a win pays; retry stake and loss recovery; whether the casino is shared or personal; limb selection and effects; save/restart rules; town availability before victory; upgrade choices and meta progression; endless retirement rules; content rating and comfort/accessibility. Keep these configurable or explicitly prototype-only until approved.
