# Steam cosmetics, tool skins and final playtest
Owner-supplied candidate research; condensed, uncompiled and untested.

## SteamCosmeticBridge.cs
Persistent MonoBehaviour singleton using Facepunch.Steamworks (Steamworks.NET alternative requires different API). Test AppID 480 (Spacewar); SteamClient.Init(appId,true), sync unlocked cosmetics, catch initialization failure and fall back to local JSON. Update calls RunCallbacks; OnApplicationQuit shuts down SteamClient. UnlockSteamAchievementForCosmetic maps ID to ACH_{cosmeticId.ToUpper()}, constructs Achievement, triggers if not unlocked. SyncUnlockedCosmeticsFromSteam iterates AccountCosmeticManager catalog and imports unlocked achievement states into local saves.
Optional Steam Auto-Cloud for engineer_cosmetics.json under Unity persistentDataPath (Windows LocalLow company/game directory). Configure actual app and platform-specific paths in partner dashboard.

## Updated PlayerCosmeticSync.cs
NGO NetworkBehaviour, owner-write/everyone-read syncedHelmetIndex and syncedToolSkinIndex, both default 0. Subscribe on spawn, initialize helmet from account save, apply both visuals. ApplyLocalEquip(helmetIdx,toolSkinIdx=-1) updates owner values. Helmet meshes toggle by index; tool skins validate index and assign chosen sharedMaterial to drillBodyRenderer and wrenchBodyRenderer. Material variants: Default Yellow, Scorched Black, Hazard Chrome, Solid Gold. Tool skin persistence proposed but not implemented.

## Playtest checklist
### Scene/network prefabs
- Single persistent NetworkManager in Bootstrap_Menu, not hub or tower.
- Verify player, dropped socket, monster, dynamically spawned pipe, crate and blueprint NetworkObject/prefab registration.
- Fractured pipe debris remains local cosmetic physics, not individually networked.
### Solo
- Start local host; verify tower stack Y=0,-10,-20 and shaft/stair traversal via appropriate NavMeshLinks.
- Matching socket tightens bolt, seals pipe and credits shift Flux once. Wrong socket pops off with physics and audio.
- Ladder W/S avoids fall damage; uncontrolled two-floor drop deducts HP.
### Two-player co-op
- Host and join using Relay code; verify both players in hub and mutual helmet/tool skin visibility.
- Separate players vertically; verify positional Vivox voice and muffled monster audio through floors.
- Down player 1, verify VHS bodycam follows player 2; revive and restore camera. Wipe both, verify unbanked Flux loss and hub return.

## Review notes
- Verify Steam SDK version, initialization/callback policy, achievement readiness and API results. AppID 480 cannot validate custom production achievements. Use explicit achievement mapping and invariant casing; initialize after cosmetic manager and Steam stats readiness. Avoid recursive unlock/sync loops.
- Steam achievements are not a general-purpose save synchronization system. Define merge policy, offline fallback, cloud conflicts, account isolation and durable local saves. Steamworks.NET is not drop-in compatible.
- Persist stable cosmetic IDs, validate network selections, clean event subscriptions, preserve multi-material renderer slots and independent tool skins. Apply skins to actual equipped/dropped item lifecycle where intended.
- Vivox spatialization does not automatically establish vertical binaural localization or wall occlusion. Test with separate devices/accounts and actual builds as well as Multiplayer Play Mode.
- Expand validation to dedicated server, late join, disconnect/reconnect, duplicate transactions, scene transitions, save corruption, accessibility and performance. Record exact build SHA, package versions, expected/actual results and logs.
- No production-ready claim: all supplied systems are candidate prototypes, not integrated or validated. No production changes or tests. Scripts preserved in condensed form.
