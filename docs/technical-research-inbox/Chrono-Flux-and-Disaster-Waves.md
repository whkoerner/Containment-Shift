# Chrono-flux and disaster waves
Owner-supplied design and experimental implementation reference; condensed, uncompiled and untested.

## Mapping to Containment Shift
- 4D time-space flux: PipeNode, PipeNetworkManager, PipeLiquidURP; deep iridescent indigo/violet base, electric cyan/gold highlights.
- Load-bearing damper nodes: GoalTank-like devices in structural sectors absorb disaster shockwaves when charged.
- Aftershocks: FacilityStructuralIntegrity and ExplosivePipeRupture; uncharged dampers cause damage, ruptures and collapse.
- Emergency repairs: PlayerToolController wrench and HydraulicSupportStrut.
- Containment breaches: independent encounter director; dimensional anomalies attracted by unstable flux and structural ruptures. Spider-Cat, Sound Hunters, Voice Mimics and time-echo hallucinations are candidate entities.

## DisasterWaveController.cs
NGO NetworkBehaviour. DisasterType enum SeismicEarthquake, AbyssalTsunami, MagmaThermalSurge. LoadBearingDamper contains sectorName, damperTankNode and linkedRoom. Parameters timeBetweenDisasters=55s, warningLeadTime=18s, uncontainedDamage=28, containedDamage=4. References warningBannerText, facilityAlarmSource, disasterWarningSiren, earthquakeRumbleClip. NetworkVariables targetDamperIndex=-1, incomingDisaster=SeismicEarthquake, countdownTimer=0.
- OnNetworkSpawn server initializes cycle timer to 55s.
- Update displays warning on peers; server waits until cycle expires, then starts warning, or decrements countdown and resolves impact.
- StartDisasterWarning sets active, countdown 18s, randomly chooses damper and disaster type, broadcasts warning audio.
- ResolveDisasterImpact clears warning, resets cycle, validates index. Contained if tank exists, not burst, fill >=.85. Contained: set fill to zero, report 4 structural damage at tank. Uncontained: report 28 damage at tank or manager position, attempt two random pipe bursts, collapse linked room if integrity <65. Broadcast impact audio at .45 volume if contained, 1 otherwise.
- BurstRandomPipes selects from allPipes with replacement, only damages StandardPipe nodes.
- Warning display stable text "CHRONO-FLUX CONTAINMENT: STABLE" in teal (.3,.9,.7); otherwise disaster name, countdown F1 and target sector, yellow/red PingPong at Time.time*4.
- Audio RPCs play warning siren and earthquake rumble.

## Owner gameplay direction
Urgency comes from routing flux to threatened sectors rather than a static countdown. Successful waves still cause wear; players repair pipes, brace rooms, restore power or abandon damaged wings and return to Shift Extraction Pod. Dimensional anomalies are thematically linked to unstable time-space fluid and breaches.

## Review notes (not tested)
- Reconcile with authoritative Creative Bible and existing coolant/disaster simulation; this is a candidate extension, not an approved replacement.
- Fill proxy is not pressure or stored energy. Model damper charge, absorption capacity, depletion and recharge through existing authoritative solver; direct fill reset may be overwritten next tick.
- Default warning starts after 55s and impact after another 18s (73s cycle); clarify intended cadence. Ensure warning duration is feasible for generated routes and repair tasks.
- Use stable damper IDs and replicated mission state rather than assuming identical list ordering. Validate available/reachable dampers, null manager and room references, late join and round lifecycle.
- Random pipe attempts can select duplicates, nonstandard or already burst pipes; select eligible distinct pipes in affected sector if local damage intended. Use independent recorded encounter RNG.
- Disaster types currently differ only in label; define distinct mechanical effects and telegraphs before claiming implementation. Anomaly attraction is proposed, not implemented.
- Coordinate structural damage, cascading collapse, power and AI pacing to avoid duplicate penalties or unwinnable routes. Protect extraction and allow meaningful counterplay.
- Use bounded countdown replication or server timestamps; avoid rapid flashing, provide accessible warning cues. Test successful/failed absorption, simultaneous damage, multiple waves, procedural reachability and multiplayer.
- Full script not archived verbatim; interfaces, algorithm, parameters and thematic mapping preserved as condensed notes.
