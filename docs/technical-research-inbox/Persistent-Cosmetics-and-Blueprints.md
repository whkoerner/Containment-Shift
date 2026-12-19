# Persistent cosmetics and blueprints
Owner-supplied candidate research; condensed, uncompiled and untested.

## AccountCosmeticManager.cs
Persistent MonoBehaviour singleton. CosmeticDefinition contains cosmeticId, displayName, unlockedByDefault. CosmeticSaveData contains unlockedIds list and equippedHelmetIndex=0. JSON via JsonUtility at Application.persistentDataPath/engineer_cosmetics.json. Awake loads save, ensures default unlocks and saves. UnlockCosmetic ignores empty/duplicate IDs, persists immediately. EquipHelmet validates catalog index and unlocked ID, saves index and calls local PlayerCosmeticSync.ApplyLocalEquip. Cloud Save optional, not implemented.

## CosmeticBlueprintPickup.cs
NGO NetworkBehaviour, unlockCosmeticId="helmet_welder", blueprintDisplayName="Welder Mask Schematic". E interaction calls unrestricted CollectBlueprintServerRpc, broadcasts UnlockForSquadClientRpc to persist unlock on each client, despawns blueprint. Rare crate or secret room behind destructible walls. Alternative extraction-gated pending rewards proposed, not implemented.

## PlayerCosmeticSync.cs
Helmet meshes attached to head bone in catalog order: StandardHardhat, WelderMask, DualBeamHelmet, CrackedHazmatHood. Owner-writable NetworkVariable<int> syncedHelmetIndex=0, everyone reads. OnNetworkSpawn subscribes to changes, owner submits saved index, applies visuals. ApplyLocalEquip owner-only; UpdateHelmetVisuals activates matching mesh.

## WardrobeLockerUI.cs
Physical locker in hub/menu. TMP cosmeticNameText/statusText, previous/next/equip buttons. Preview starts at equipped index, wraps catalog. Locked name "??? [LOCKED SCHEMATIC]", red FIND BLUEPRINT IN TOWER; equipped green EQUIPPED; unlocked gold UNLOCKED. Equip enabled only for unlocked non-equipped item. Actual 3D preview/locked silhouettes proposed, not implemented.

## Discoveries and achievements
- Flux-Singed Welder Mask: rare crates on floor 4+.
- Dual-Beam Mining Helmet: extract with 0% flashlight battery.
- Golden 14mm Hardhat: harvest 1,000+ cumulative Pure Flux.
- Cracked Bodycam Visor: survive close-range pipe explosion.
- Other candidate IDs: hardhat_hazard, visor_cracked, drill_gold.
Cosmetics persist across solo deaths and failed cooperative quotas; no gameplay stat advantages or real-money random purchases proposed.

## Review notes
- Prefer stable cosmetic IDs over catalog indices for persistence and version compatibility; validate catalog membership and provide fallback starter gear. Separate helmet, visor and tool skin slots.
- Local JSON is device-local, not authenticated account persistence. Handle malformed files, IO errors, atomic writes, schema migration and backups; cloud sync optional.
- Validate blueprint interaction on server (sender, alive state, distance, LOS, eligibility, one-time collection). Decide immediate squad unlock versus extraction-gated survivor rewards; supplied code grants immediately to connected clients, contrary to extraction-gated concept. Track pending rewards and idempotent grants if extraction required.
- Owner-written appearance needs bounds validation and cosmetic-only enforcement. Do not trust local unlock files for competitive entitlements. Handle late join and unsubscribe callbacks.
- Wardrobe needs safe null/index checks, preview rendering, input lifecycle and catalog refresh. Ensure cosmetics do not alter colliders, light output or visibility advantage.
- Achievement tracking should use authoritative gameplay events and durable cumulative counters. Define survival and extraction eligibility.
- Candidate Studio assets: hardhats, welder mask, dual-beam helmet, cracked hazmat hood/bodycam visor, gold tool skins, schematic tubes, wardrobe locker; standardized head/tool anchors, material variants and LODs.
- Test restart, corrupt saves, catalog reorder, duplicate pickup, failed extraction, remote appearance, late join and quota reset. No production changes or tests; supplied scripts preserved in condensed form.
