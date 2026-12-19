# Minimal HUD and diegetic extraction monitor
Owner-supplied experimental reference; condensed, uncompiled and untested.

## HorrorPlayerHUD.cs
Screen Space Overlay Canvas; Unity UI, TMPro, NGO. Fields: Slider batteryBar, Image batteryFillImage, radarPulseRing, crosshairDot; TextMeshProUGUI promptText; interactCheckDistance=2.8; GameObject downedOverlayPanel.
- Update binds local NetworkManager.Singleton.LocalClient.PlayerObject to PlayerToolController, MultiplayerPlayerRagdoll and tools.playerCamera (fallback Camera.main).
- Show downed overlay when isDead; clear prompt and return. Proposed vignette and proximity-mic help text.
- Battery ratio currentBattery/maxBattery; red below .2, otherwise RGB (.85,.92,.85).
- Q sets radar alpha .85; MoveTowards zero at 1.4/s; scale = 1 + (.85-alpha)*1.8.
- Context raycast from local camera: dead ragdoll parent -> "[E] Drag Teammate"; ObjectiveItem -> "[F] Take {itemName} (${itemValue})"; burst PipeNode -> "[LMB] Weld Burst Pipe"; valve -> "[E] Turn Valve"; otherwise blank.

## ExtractionQuotaMonitor.cs
World Space Canvas 400x250, scale .005, mounted on physical monitor in extraction pod/elevator/safe room. References ExtractionZoneController, quotaValueText, pipeStatusText, readyBannerText, screenBackground.
- Read currentDepositedValue and requiredItemValue; show QUOTA: current / required or N/A.
- Optional requiredSystemPipe.fluidFillLevel >= .99; show rounded percentage or BYPASSED.
- Ready = quotaMet && pipesMet; banner ">> READY FOR EXTRACTION <<" or "OBJECTIVES INCOMPLETE".
- Pending background RGBA (.18,.04,.04,.95); ready (.04,.22,.08,.95).

## Owner polish suggestions
- Battery CanvasGroup alpha 1 for 2 seconds after flashlight toggle, then fade to .15.
- Handheld radar world-space display with blips on scanner model; player looks down to read it.
- Monitor point light range 2.5m matching red/green screen state, illuminating nearby players.
- Minimal screen UI preserves dark hallway immersion; shared physical objective monitor encourages squad gathering.

## Review notes (not tested)
- Bind/unbind local player on spawn, despawn, respawn and session change; guard missing promptText and maxBattery <=0. Use existing camera and input contracts.
- Trigger radar animation on accepted tool activation, not raw Q; prompts should reflect authoritative interaction eligibility, equipped tools, range, remapped bindings and localization.
- Use existing interaction query and explicit masks; avoid self hits and duplicated raycasts. Resolve components on parent where needed.
- Use event-driven UI updates or bounded refresh rather than allocating strings every frame; reset overlays/radar on death and revive.
- Show mic status only when actually active and consented; avoid implying recording or voice availability.
- Monitor should consume authoritative mission readiness, not duplicate quota/pipe logic. Fill is not actual pressure. Include extraction state and accessibility cues beyond red/green.
- Test multiple local/remote players, late join, respawn, missing references, UI scaling, readability, lighting cost and actual Unity URP.
- Full scripts not archived verbatim; interfaces, behavior, parameters and polish preserved as condensed notes.
