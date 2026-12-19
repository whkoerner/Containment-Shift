# Custom seeds and dynamic loot
Owner-supplied experimental research; condensed, uncompiled and untested.

## GameSessionSettings.cs
Static SelectedMapSeed=0, HasCustomSeed=false. SetSeedFromInput: blank selects Math.Abs(Guid.NewGuid().GetHashCode()); numeric input parses int and applies Math.Abs; otherwise unchecked hash starting at 23, iterating trimmed uppercase invariant characters with hash=hash*31+c, then Math.Abs(hash).
Lobby customSeedInput TMP field; call SetSeedFromInput before mission scene load; server assigns selected seed to generator layoutSeed on network spawn. Stable text hash replaces process-dependent string.GetHashCode.

## UnseededLootAndMimicSpawner.cs
NGO NetworkBehaviour; realLootPrefabs, disguisedMimicPrefab, anchorFillRatio=.55, mimicSwapChance=.18, minValueMultiplier=.75, maxValueMultiplier=1.45.
SpawnUnseededLootAndMimics(List<Transform> allRoomLootAnchors): server only, reject empty/null list; independent System.Random(Guid.NewGuid().GetHashCode() ^ Environment.TickCount). Copy anchors, Fisher-Yates shuffle from last index down to 1 with swap index Next(0,i+1). Spawn count RoundToInt(count*anchorFillRatio). Skip null anchors. Roll mimic probability; instantiate and Spawn(true) mimic or randomly selected real loot prefab. For ObjectiveItem multiply itemValue by uniform random multiplier .75–1.45 and round.
Owner safeguard: sum real loot values and add items if total below 1.5 times required extraction quota.
Owner design: share layout seeds such as SECTOR9, CATACOMB or numeric seeds; preserve geometry, pipe topology and destructible shortcuts while loot locations, values, mimics and encounters vary each run.

## Review notes (not tested)
- This revises earlier proposal of seeded loot placement; preserve both as candidate policies (fixed challenge loot versus dynamic standard runs), pending creative approval.
- Math.Abs(int.MinValue) throws; zero can conflict with seed sentinel. Define full seed domain and stable canonical hash/version, test edge cases and Unicode normalization.
- Static settings are process-local; server owns session seed, resets stale values and replicates authoritative configuration through existing session contracts.
- Record independent loot and encounter run seeds for debugging; use stable anchor IDs, deduplicate anchors, filter valid/reachable anchors before shuffling and ensure generation readiness.
- Assign randomized item value before network spawn and replicate it via authoritative item state; plain MonoBehaviour field does not synchronize. Validate prefab registration, value ranges, mimic budget, spawn clearance and repeat invocation.
- Quota safeguard is proposed, not implemented. Total value alone does not guarantee accessible loot or solvable objectives. Validate reachable value, reserve safe real-loot anchors, cap retries and adjust quota or report impossible configuration.
- Coordinate existing procedural generation, inventory, mission and AI director contracts. Test same layout hash with varying loot, fixed-run replay, late join, empty anchors, extreme seeds and quota feasibility.
- Full scripts not archived verbatim; algorithms, interfaces, parameters and design preserved as condensed notes.
