# Solo perk draft and floor transitions
Owner-supplied candidate research; condensed, uncompiled and untested.

## PerkDraftUI.cs
Local MonoBehaviour singleton; PerkCardWidgets struct contains Button, TMP title and description. References draftPanel, headerText, three cards; facilitySceneName="Facility_Level_01"; currentRolledPerks list.
- Awake sets Instance and hides panel.
- OpenDraftScreen checks RoguelikeRunManager, calls RollThreePerks, displays FLOOR {currentFloor} STABILIZED — CHOOSE UPGRADE.
- Populate available cards with perk names/descriptions; capture each index in listener, remove previous listeners, hide unused cards.
- Show panel, set Time.timeScale=0, unlock and show cursor.
- OnPerkCardSelected resolves selected perk, calls SelectPerkAndDescend, hides panel, restores timeScale=1 and FPS cursor, loads facility via NGO SceneManager.LoadScene Single.

## Setup and integration
PerkDraftCanvas with Horizontal Layout Group and three cards; hidden panel initially. ExtractionElevator proposed hook opens draft instead of returning to lobby when solo floor completes. Proposed pressureBuildRate += (floor-1)*2.5 in NetworkFluxPipe.Start. Referenced hierarchy SVG not supplied.

## Review notes
- Use explicit solo mode, not ConnectedClients.Count==1. Server validates floor completion and offered perk ID; lock draft against duplicate selections and rerolls.
- Keep controller active even if panel hidden; initialize singleton before extraction. Handle empty pool, missing widgets, listener cleanup and invalid indices.
- Use authoritative draft phase to suspend hazards and timers rather than global timeScale; preserve previous pause/cursor state and restore on failure or exit.
- Await scene transition readiness, handle load failure, clean old floor objects and preserve run state. Avoid duplicate extraction banking or quota updates in solo mode.
- Derive pressure rate from immutable base stats, not repeated additive initialization. Example base 10 gives floor 1=10, floor 4=17.5 units/s. Cap difficulty and validate repair feasibility; integrate existing flux solver.
- Test repeated clicks, empty pool, restart, scene failure, perk persistence, solo/co-op separation and difficulty scaling.
- Full script not archived verbatim; behavior, interfaces and parameters preserved. No production changes or tests.
