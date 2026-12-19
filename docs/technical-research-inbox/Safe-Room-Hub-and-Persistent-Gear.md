# Safe room hub and persistent gear
Owner-supplied candidate research; condensed, uncompiled and untested.

## Design
Persistent industrial airlock or maintenance lift hub between cooperative shifts. Monster-free rest area, automatic health restoration, teammate revival and full flashlight recharge. Diegetic bank, quota and shifts-remaining monitors; physical shop terminal and tool delivery workbench; host-only next-shift lever, proposed requirement that everyone be inside elevator. Solo maintenance airlocks every three floors (3, 6, 9...) offer healing, recharge and one-of-three perk draft before descent.

## SafeRoomHubManager.cs
NGO NetworkBehaviour with TMP fluxBankScreenText, quotaScreenText, shiftDayScreenText and towerFacilitySceneName="Facility_Level_01".
- OnNetworkSpawn: server RestoreAllEngineers; update monitors.
- RestoreAllEngineers iterates NetworkPlayerHealth.AllPlayers, requests revival if dead, sets currentHealth to maxHealth, finds child PlayerFlashlight and calls RechargeBattery(100).
- Update refreshes monitors: AVAILABLE FLUX / totalBankedFlux F; COMPANY QUOTA / quotaProgress / currentQuota F; SHIFTS LEFT / shiftsRemaining.
- PullNextShiftLeverServerRpc(RequireOwnership=false, ServerRpcParams): only sender equal to NetworkManager.ServerClientId may launch; NGO SceneManager.LoadScene Single.

## PersistentGearRack.cs concept
No implementation supplied. Carry purchased equipment through player inventory or equipped slots across scene transitions; preserve unclaimed gear in hub rack/workbench. Integrate LobbyFluxShop and existing inventory/grab contracts.

## Review notes
- Safe-zone spawn exclusion, occupancy validation and gear persistence are proposed, not implemented. Ensure AI cannot enter or attack through hub boundaries; define safe-zone collision and navigation rules.
- Restore players after authoritative scene/player readiness, including late arrivals. Use trusted server revival and recharge methods; prior RechargeBattery is owner-only and adding 100 may not fill upgraded capacity. Reset injury, bleeding, ragdoll, camera and drag state consistently.
- Host-only launch does not validate readiness or elevator occupancy; check phase, authorized requester, living roster, scene availability and duplicate launch. Define dedicated-server policy.
- NGO player and child object persistence is not automatic in all scene/session configurations. Use stable item IDs, authoritative inventory/rack records, supported network parenting and explicit scene lifetime. Preserve durability, socket size and upgrades; prevent duplication or loss.
- Prefer event-driven monitor updates and clean subscriptions. Integrate existing Annex lobby, extraction, quota, Flux economy and solo perk systems rather than duplicate managers.
- Mid-tower safe rooms need explicit safe phase, one-time restoration/perk policy and protection from farming exploits. Preserve cooperative and solo progression distinctions.
- Candidate Studio assets: sealed airlock, blast door, maintenance lift, workbench, tool rack, delivery chute, wall monitors, launch lever and perk terminal with functional pivots and anchors.
- Test host/client scene transitions, revival, upgraded battery recharge, purchased gear persistence, reconnect, safe-zone protection and solo checkpoints. Full script not archived verbatim; interfaces and behavior preserved. No production changes or tests.
