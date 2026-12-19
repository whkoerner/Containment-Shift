# Game loop and scene orchestration
Owner-supplied candidate research; condensed, uncompiled and untested.

## Proposed scenes
- Bootstrap_Menu (index 0): NetworkManager, CoopSessionManager, ProximityVoiceManager, GameLoopManager, menu/join UI.
- SafeRoom_Hub (index 1): SafeRoomHubManager, LobbyFluxShop, LobbyReadyManager, quota monitors, descend lever.
- Tower_Facility (index 2): VerticalTowerGenerator, TowerMobDirector, pipes, crates, extraction.
- RunSummary: proposed fourth scene; index and implementation not supplied.

## GameLoopManager.cs
Persistent MonoBehaviour singleton with DontDestroyOnLoad. GameMode enum CoopQuotaShift and SoloRoguelikeTower; activeMode private setter. Scene names configurable.
LaunchCoopSafeRoom sets co-op mode and server loads hub through NGO SceneManager.
LaunchSoloRoguelikeRun sets solo mode, invokes RoguelikeRunManager.StartSoloRun (local host/reset perks), then loads tower.
StartTowerShift server loads tower.
HandleShiftEnded server routes co-op to hub; solo survival opens PerkDraftUI, solo failure returns to menu.
ReturnToMainMenu requests voice channel leave, shuts down listening NetworkManager, then loads bootstrap via local SceneManager.

## Gameplay paths
Co-op: authenticate/create or join Relay session, proximity voice, hub ready checks/shop/quota, launch shift, generate tower and navigation, repair pipes/scavenge/evade entities, resolve extraction and bank Flux exactly once, check three-shift quota, return to hub and restore players.
Solo: local host, tower descent, depth-based encounters, mid-tower or bottom elevator perk draft, deeper tower generation with increasing difficulty, permadeath and summary/meta-progression.
Preserve distinction between continuous tower decks and successive tower runs; exact progression policy remains open.

## Review notes
- Integrate existing Annex session controls and procedural architecture rather than replacing working systems or creating duplicate managers. Scene names are proposals, not verified repository paths.
- Explicit authoritative session mode and lifecycle phases; replicate mode to clients and late joiners. Guard duplicate transitions, startup failures and unauthorized requests. Wait for session/NGO readiness before loading.
- Use one persistent NetworkManager; define lifetime and spawn rules for networked managers and players. Bootstrap reload must not duplicate persistent objects. Do not assume held network objects persist automatically; use authoritative inventory records.
- Await voice leave and network shutdown before local menu load; handle disconnect, host loss and cancellation. Reset solo state, cursor, pause, subscriptions and scene resources.
- Resolve extraction, quota, Flux banking, wipe and rewards in a single idempotent server transaction before scene changes. RunSummary and meta-progression remain unimplemented.
- Gate gameplay on scene-load completion, generation/navigation readiness and safe spawn assignment. Use supported network teleport authority and reset movement/fall history; handle late join and reconnect.
- Solo local hosting must prevent unintended remote joins and not require cloud voice. Perk selection must not duplicate scene loads.
- Test full co-op and solo cycles, failed startup/load, repeated extraction, gear persistence, late join, disconnect, return to menu and restart. No production changes or tests; supplied script preserved in condensed form.
