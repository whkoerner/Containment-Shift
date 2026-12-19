# Flux quota and elevator extraction
Owner-supplied candidate gameplay research; condensed, uncompiled and untested.

## ShiftQuotaManager.cs
Persistent NGO NetworkBehaviour singleton alongside FluxCurrencyManager. startingQuota=250, quotaIncreasePerCycle=150, shiftsPerCycle=3. NetworkVariables currentQuota=250, quotaProgress=0, shiftsRemaining=3. Awake rejects duplicates and calls DontDestroyOnLoad; server OnNetworkSpawn initializes quota and remaining shifts.
- ServerCompleteShift(bankedShiftFlux) adds earnings to quota progress, decrements shifts and checks deadline.
- ServerFailShiftDueToWipe decrements shifts without earnings.
- At deadline, meeting quota resets progress to zero, increases quota by 150 and restores three shifts. Failure resets quota/progress/shifts and clears banked Flux.

## ExtractionElevator.cs
NGO NetworkBehaviour on elevator trigger. shiftDurationSeconds=240, lobbySceneName="LobbyScene", elevatorDoor, TMP timerDisplayText. NetworkVariable<float> timeRemaining=240; HashSet<ulong> playersInsideElevator; isExtracting flag.
- Server initializes timer; Update displays MM:SS, decrements server timer and automatically triggers extraction at zero.
- Server trigger enter/exit tracks player NetworkObject owner IDs.
- TriggerExtractionServerRpc, RequireOwnership=false, guards duplicate extraction, broadcasts door closure. If tracked occupancy nonempty, capture currentShiftFlux, bank it, notify quota manager of earnings. Otherwise wipe unbanked flux and consume shift. Invoke ReturnToLobby after 3s.
- CheckForEarlySquadWipe(alivePlayersCount) clears occupancy and extracts if zero alive.
- CloseDoorsClientRpc sets door localPosition zero and emits sound radius 25m priority 3. ReturnToLobby uses NGO SceneManager.LoadScene Single.

## Owner gameplay direction
At least one living engineer inside lift banks all harvested shift Flux; early departure trades potential earnings for safety, may leave teammates behind. Entire squad dead or outside at deadline loses unbanked earnings and consumes one shift. Three-shift quota cycle escalates after success.

## Review notes
- Occupancy count does not check alive status. Resolve authoritative living participants at departure, handle multiple colliders, ragdolls, disconnects and stale trigger entries. Define fate of left-behind players and rescue eligibility.
- Validate lever requester, proximity, phase and departure authorization; automatic timeout should call trusted server method. Make extraction and quota transactions idempotent with unique shift IDs.
- Quota comment claims excess rollover but implementation resets progress to zero; choose policy explicitly. Define whether spending banked Flux affects quota (sample treats quota as cumulative earnings).
- Reconcile four-minute timer and early departure with prior four-wave/60-second evacuation proposal; preserve both as candidate pacing policies pending creative approval.
- Persistent NGO objects need explicit session lifecycle and durable save policy; avoid resetting quota on scene respawn. Validate dependencies, nonnegative amounts and overflow.
- Door collision and gameplay noise must update on server; replicate persistent departure state and use transient client effects. Use server timestamps and scene readiness callbacks rather than relying solely on Invoke.
- Integrate existing extraction, round progression, squad wipe, flux bank and session controls rather than duplicate managers. Test partial survival, dead bodies inside, simultaneous lever pulls, timeout, quota success/failure, reconnect and repeated shifts.
- Full scripts not archived verbatim; interfaces, parameters and behavior preserved. No production changes or tests.
