# Three-slot inventory and Engineer HUD
Owner-supplied candidate research; condensed, uncompiled and untested.

## PlayerInventory.cs
NGO NetworkBehaviour, three toolSlots (drill, wrench, utility flare/defib), HandMount under CameraPivot, dropOrigin, interactRange 2.8m, interactableLayer. Owner-writable NetworkVariable<int> activeSlotIndex=0; spawn binds owner camera and slot-change callback, refreshes visuals by activating selected child only. Keys 1/2/3 and bidirectional scroll select slot. G attempts active flare throw: owner sends camera forward via RequestThrowFlareServerRpc and clears local slot; server resolves active tool, unparents it and calls ServerThrowFlare(direction,13). General pickup/drop not implemented.

## EngineerHUD.cs
Local overlay or visor/wrist canvas. Filled Image bars for stamina, battery, mic; TMP shiftFluxText and interactPromptText, reticleDot, promptRange 2.8m. Bind local player via NGO LocalClient.PlayerObject to HorrorPlayerController, PlayerFlashlight and VoiceMonsterAlert; camera fallback Camera.main.
- Proposed StaminaNormalized=currentStamina/maxStamina and BatteryNormalized=currentBattery/maxBattery public properties; actual stamina/battery assignments commented out. Battery red below 20%, otherwise cyan.
- Mic fill clamp01(currentMicLoudness/screamThreshold), red at .85 normalized or above, otherwise green (.3,1,.4). RMS amplitude, not calibrated decibels.
- UNBANKED FLUX: {currentShiftFlux} F from FluxCurrencyManager.
- Center ray prompts: [E] Equip {socketSize} Socket (yellow); [Hold LMB] Tighten Bolt (cyan); [Click LMB] Crank Heavy Valve (cyan); [LMB] Pry Open Supply Crate (gold 1,.75,.2); [E] Revive Engineer (green). Empty view clears prompt and sets reticle white alpha .45.
- Referenced hierarchy SVG not supplied.

## Review notes
- Active slot synchronization does not synchronize item contents or guarantee scene persistence. Reuse existing inventory/grab contracts with server-owned item IDs, slot records and atomic pickup/drop/throw transactions; validate ownership, alive state, equipped item and aim. Do not clear local slot before server acceptance. Host shares local/server state; current code can diverge on remote clients.
- Use supported NGO parenting and separate first-person visuals from spawned gameplay objects. Avoid deactivating network objects for slot presentation. Handle late join, reconnect, death, scene transitions and gear persistence.
- Unify input with existing Annex controls, tool actions and pause suppression. Prevent conflicting G/E/LMB bindings and unauthorized interactions. Prompts must reflect actual equipped tool, range, line of sight and eligibility.
- Bind HUD to active local camera and player lifecycle; clean subscriptions. Implement normalized properties with zero-capacity guards and consistent names. Use authoritative battery/stamina where gameplay relevant. Mic meter respects consent/mute and does not imply actual monster detection threshold at .85.
- Candidate assets: hand mount, three-slot icons, visor/wrist display, reticle and tool-specific interaction metadata.
- Test remote and host slot switching, throw acceptance/rejection, gear persistence, death/revive, HUD rebinding, empty slots and accessibility. No production changes or tests; supplied scripts preserved in condensed form.
