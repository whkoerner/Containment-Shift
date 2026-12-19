# Solo Containment Run
Owner-supplied candidate gameplay research; condensed, uncompiled and untested.

## Mode design
Reuse existing NGO gameplay through a local-only host session. Descend escalating facility floors with increasing pipe counts, shorter pressure deadlines, mixed disasters and more entities. Example: floor 1 earthquake pipes; floor 4 lightning/tornado pipes and two monsters. Clear required pipes and reach elevator, pause active gameplay, draft one of three randomized perks, descend. Scavenge special crates. Permadeath ends run; proposed fraction of harvested Flux becomes persistent Blueprint Credits unlocking starting perks or crate items.

## RoguelikeRunManager.cs
Persistent NetworkBehaviour singleton, DontDestroyOnLoad. RunPerk class: perkName, description, PerkType enum DrillSpeed, MagneticGrip, QuietMotor, ExtraHealth, FluxMultiplier; float value. allAvailablePerks list. Initial floor=1, drillSpeedMultiplier=1, noiseReductionMultiplier=1, socketGripResistance=0, fluxHarvestMultiplier=1.
- StartSoloRun resets stats and calls NetworkManager.Singleton.StartHost().
- RollThreePerks copies pool and samples without replacement using Random.Range, up to three entries.
- SelectPerkAndDescend adds drill speed or flux multiplier; subtracts quiet motor value with floor .1; adds grip resistance clamped 0–1; increments floor and logs selection. ExtraHealth enum has no implementation.

## Proposed perk pool
- Magnetic Chuck Coil: +.50 socket retention chance against rupture or mismatch.
- Brushless Stealth Motor: subtract .35 noise multiplier.
- Overclocked Impact Drive: +.30 drilling speed multiplier.
- Flux Siphon Capacitor: +.25 harvest multiplier.
- Emergency Auto-Defib: legendary one-time self-revival at 25 HP with fictional stun flash.

## Integration
NetworkFluxDrill.ServerPopOffSocket checks server RNG against grip resistance before detachment. NetworkPlayerHealth death handling should route solo mode to summary (floors cleared, total Flux, restart) rather than teammate bodycam. Integrate existing crate, flux economy, injury, tool, extraction and round progression contracts.

## Review notes
- Explicit session mode is required; one connected player does not imply solo mode. Local host must prevent unintended remote joins and handle startup/shutdown errors.
- Keep authoritative run state, stable perk IDs and offered-choice validation. Use independent recorded RNG streams, unique perk choices and idempotent floor completion. Do not accept arbitrary perk objects or values from UI.
- Actual floor loading, difficulty scaling, perk UI, Flux costs, pause, ExtraHealth, auto-defib and meta-progression are not implemented. Use phase-based simulation suspension rather than indiscriminate global timeScale changes.
- Apply speed to authoritative repair progress, noise to server sound events and harvest bonuses to reward accounting without violating physical flux conservation. Define stacking caps and distinguish socket mismatch from disaster resistance.
- Resolve auto-defib before terminal death/wipe; consume once atomically. Define blueprint conversion rate, save format/version and unlock policy. Keep solo and cooperative progression separate unless explicitly approved.
- Preserve existing procedural generation and co-op systems; optional mode, not replacement. Test floor transitions, death/restart, perk stacking, save/reload, local offline hosting and co-op regressions.
- Full script not archived verbatim; interfaces, algorithms, parameters and design preserved. No production changes or tests.
