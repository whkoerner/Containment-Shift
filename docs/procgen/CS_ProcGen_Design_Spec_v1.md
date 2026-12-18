# Containment Shift | Procedural Generation Design Specification

**Profile:** `cs-owner-procgen-v1`  
**Status:** Owner-selected design preferences; proposed implementation mappings and gates, not a claim of existing functionality.  
**Revision:** 1.0 | 2026-12-17 | **Scope:** solo-capable, 1-4 player industrial cooperative horror.

## 1. Creative direction

Build Minecraft-scale *meaningful combinatorial variety* with the physical cooperation of R.E.P.O. and the emergent horror of Content Warning and Lethal Company. Do not copy assets or proprietary code. The distinctive mechanic is an industrial facility whose equipment, infrastructure, environmental conditions and player choices interact. A high variety score does not mean a high population, failure rate, difficulty or production scope.

The owner wants relatively sparse, behaviorally varied threats; slow-building tension instead of frequent jump scares; many usable rooms, routes and engineering solutions; generous but physically consequential loot; varied objectives; and persistent campaign consequences. Facility generation must be believable, navigable and solo-solvable. Dynamic events must produce decisions, not just spectacle.

**Priority:** playable cooperative engineering vertical slice first, then extend the number of independent, compatible content layers. Existing milestone and verification gates remain open until their acceptance evidence passes. No infinite physical world, unrestricted generated assets, complete fluid CFD, or all-feature launch commitment is implied.

## 2. Profile contract and calibration

`CS_ProcGen_Profile_v1.json` is the machine-readable companion to this specification. It contains all 104 owner-selected scores, stable IDs, semantic kinds and intended mappings. Preserve the exact scores; tune implementation mappings independently, and record proposed changes rather than silently rewriting the owner's preferences.

The 0-10 ratings express relative design preferences, not percentages, counts, probabilities, budgets or guaranteed feature coverage. The mapping depends on semantic kind:

| Kind | Meaning at 0 | Meaning at 10 |
|---|---|---|
| variety | One valid baseline option | Broad distinct compatible catalog |
| variation | Fixed baseline parameters | Wide but bounded parameter range or placement distribution |
| quantity | Minimum/none where optional | High bounded count/density, scaled by context |
| frequency | No optional events | Frequent opportunities subject to cooldowns and pacing |
| availability | Feature rarely or never eligible | Broad eligibility where applicable; rarity and safety still independent |
| spread | Fixed baseline distribution | Wide bounded distribution about a separately set center |
| intensity | Low/off optional effect | Strong but fair bounded effects |
| depth | Minimal independent behavior | Rich interactions/choices bounded by complexity and performance |
| coherence | Basic valid layout | Strong contextual and functional consistency |
| mix | Mostly authored assembly | Mostly algorithmic composition of curated content |

A 0 value does not remove essential safety, navigation, onboarding or baseline gameplay. A 10 does not override hard constraints. For rare rewards, boss events and discoveries, maintain explicit separate rarity probabilities; availability/variety is not a direct spawn chance. Use owner settings as design-time defaults, initially via a developer profile/inspector or config file, not 104 player-facing sliders. A future player-facing accessibility or difficulty preset must be distinct from the owner profile.

**Proposed mapping model:** define a `GenerationProfile` with an integer 0..10 per stable ID, version, schema validation, canonical serialization/hash and default values. Keep a separate versioned `CalibrationProfile` with actual ranges, weights, count budgets, cooldowns, hard caps, and transforms per setting. Each subsystem maps `rating / 10` through a documented, monotonic or explicitly justified curve; it must never interpret that number directly as probability without calibration. A separate context (facility archetype, crew size, campaign tier, mission duration, difficulty baseline and performance budgets) resolves effective settings. Record resolved settings and constraint overrides in diagnostics. Every key receives a consumer or a clear deferred/unimplemented status; no silent no-ops. Unknown/duplicate keys or invalid values fail authoring validation; absent keys can only migrate through an explicit schema-version rule.

Example calibration hypotheses (not owner-approved exact tuning or measured results):
- At enemy population 4, begin with 0-3 concurrent active threats in a small early facility, including periods of zero, then scale by floor area and tier. Species variety 9 expands the eligible pool, not that count.
- At procedural/handcrafted mix 8, aim for predominantly generated mission composition from curated reusable modules. Do not measure a literal 80% of mesh or code lines.
- At objective count 6, start with one primary objective and 1-3 optional/subordinate tasks; alternative completion 10 means at least two genuinely distinct solutions where the mission supports them.
- At failure frequency 6, schedule bounded fault opportunities and quiet windows, not continuous failures. Cascade depth 9 permits linked effects, with a separately capped active-failure/event budget.
- At difficulty variation 8, increase spread within a tier without automatically increasing the mean. Protect onboarding and avoid impossible combinations.

## 3. Architecture and determinism

Respect the existing manifest-first deterministic ProcGen foundation and the accepted host-authoritative critical-state contract (verify live vault and source before work). Keep the existing seed algorithm, golden output and Unity/NGO architecture unless evidence justifies an approved version change. Use a hierarchical 64-bit master seed and stable named, independently derived streams, e.g. campaign -> region -> facility -> room/object, plus infrastructure, mission, loot, entities, ambience, encounter schedule, economy and event streams. Use stable IDs, canonical iteration order, bounded retries, explicit units and fixed versioned catalog data. New unrelated content must not reroll unrelated streams. Do not use wall-clock time, process-specific hashes, unordered iteration or platform RNG for seed-dependent content. If a generator or calibration change changes generated output, bump the appropriate version and preserve old saves through migration or an explicit compatibility policy. A profile change must not alter unrelated layers merely by globally salting every RNG stream; include effective profile identity in compatibility metadata instead.

Generation pipeline:

1. Resolve seed, versions, owner profile, calibration and mission context.
2. Generate region/environment identity, facility archetype, topology and traversal graph.
3. Generate room geometry, sockets, landmarks, access and equipment positions; check clearance and vertical routes.
4. Derive typed infrastructure graphs from real equipment IDs and room connections; validate normal function, fault opportunities and repair routes.
5. Choose a solvable objective plan, initial faults and alternative actions. Place eligible tools, loot, enemies and hazard sources using independent streams and budgets.
6. Add contextual visuals, signage, sounds, weather and coherent story fragments. Validate full manifest with bounded deterministic repair, retry and fallback; fail explicitly if no valid result exists.
7. Host publishes a canonical static manifest identity (seed, generator/catalog/profile/calibration versions and hashes, manifest hash and size). Clients regenerate only if compatible, otherwise request the bounded authoritative manifest; validate before spawning/playing. Stable IDs link geometry, doors, simulation and loot.
8. Host owns runtime equipment, damage, entity behavior, mission decisions, economy and grabbable state. Replicate snapshots/events and current state to late joiners. Physics is not assumed bit-identical across clients; only initial seeded content and explicitly deterministic rules/replays are expected to match. Persist versioned campaign outcomes separately from seed-generated baseline data.

Never accept unbounded or incompatible client manifests. Limit data size, count, allocation, chunk retries and validation work; reject malformed data and never trust clients to choose the authoritative mission. Static generation hashes are divergence checks, not authentication. Critical actions use validated host commands and revisioned state; existing owner-driven avatar position is a known technical-debt boundary, not production anti-cheat.

## 4. System constraints and cross-layer rules

- **Navigation:** all required start/objective/extraction routes pass logical connectivity and actual Unity collision/traversal checks. Optional secrets, vertical routes and destructible shortcuts cannot be mandatory unless a guaranteed alternate exists. Verify spawn clearance, stairs/ramps, player capsule, held objects and enemy navigation. Destruction must update traversal and infrastructure safely.
- **Engineering:** typed power/coolant/ventilation graphs reference actual equipment. Equipment requires appropriate resources and connections. Preserve mass/energy accounting within the chosen abstractions; explicit sources/sinks; bounded ticks, flows, temperatures and pressures. Causal failures emit readable symptoms, warnings and repair opportunities. Never generate a mandatory objective without needed tools, equipment access and an attainable plan.
- **Threat and horror:** separate species variety, active counts, encounter opportunities, individual traits, boss frequency and intensity. Budget active agents and abilities; enforce spawn fairness, cooldowns, counters and sensible ecology. Keep some quiet periods and clearly guaranteed safe contexts. False alarms and mimicry are in-world mechanics, not deceptive system or accessibility controls. Provide volume, flashing and jump-scare mitigation options when appropriate.
- **Physics and destruction:** bounded host-authoritative grabs/throws, state and damage. Validate family-specific mass/size/colliders, ownership, disconnect cleanup and late joins. Curated modular fracture states are preferred initially; cap debris, joints and replicated updates. Do not make every wall destructible or every loot item heavy. Solo players must have alternative paths or tools for mandatory carrying.
- **Mission/economy:** separate risk/reward, scarcity, loot quantity, price spread and difficulty. Contracts reflect achievable facility states; protect essential tools and progression. Outcomes may include partial success, abandonment and loss. Prevent economy exploits and excessive volatility. Persist consequences without producing campaign softlocks. Keep Shuntmarks and other accepted design contracts intact unless updated by the owner.
- **Art/audio:** procedural assembly of curated low-poly industrial modules, textures, decals, rigs and audio. Consistent signage and labels generated from IDs; maintain readable controls and color/contrast cues. Vary ambiance in response to real facility conditions; ensure important cues remain audible. Maintain content provenance and commercial-use permissions.

## 5. Ordered implementation gates

| Stage | Outcome | Owner / collaboration |
|---|---|---|
| A - contract | Complete profile registry, calibration schema, version/hash/migration rules, per-key coverage registry; existing seed/NGO contracts preserved | Sol owns contract; Claude reviews before adopting |
| B - first playable mechanism | One room, powered pump, valve reroute, gauge/alarm, a reversible failure and extraction/reward; solo and host/client; existing door/grab acceptance work continues | Sol rules and solver; Claude Unity adapters/interaction |
| C - playable generated facility | Existing archetypes become walkable with collisions, consistent manifest on clients, stable equipment IDs and safe extraction | Claude; Sol validates typed graph and solvability contracts |
| D - meaningful replayability | Multiple archetypes, objective solutions, loot/tool families, low-density enemy families, contextual hazards and bounded destruction | Claude content/physical gameplay; Sol mission/equipment/campaign rules |
| E - campaign variety | Regions, persistent outcomes, contracts/economy, richer audio/visual families and wider procedural catalogs | Shared via explicit ownership; expand only measured needs |

These are proposed implementation stages, not replacements for the repository task IDs. Read the live execution plan and map work to actual IDs. Do not advance a feature's acceptance status merely because a later foundation can be developed independently. The vertical slice has priority over completing all 104 controls.

## 6. Verification and acceptance plan

Use the repository's actual tests/CI and evidence conventions. Proposed gates (refine by measurement):
- Profile completeness: exactly 104 unique stable IDs, ratings in 0..10, no missing categories, schema validation and deterministic canonical hash; default round trip preserves every rating. Verify per-key coverage and record deferred keys. Test both low and high ratings and edge contexts; no silent fallbacks.
- Seed determinism: fixed golden fixtures; compare same seed/version/profile/context twice; preserve unrelated stream outputs under independent content changes; compare .NET/Unity Mono and IL2CPP where supported; explicit NOT RUN otherwise. Version mismatch, manifest corruption, excessive length and late join must be tested.
- Layout validity: independent validator for reachable objectives/extraction, equipment clearance, connected infrastructure and no invalid placements. Run at least a small fixed CI seed set; target 1,000+ seeds per archetype for change sweeps and larger 10,000-per-archetype characterization where resources permit. Report rejection, retry and fallback counts, invalid reasons and performance rather than hiding failures.
- Solvability: generate at least one complete feasible plan per primary mission and optional distinct alternatives where supported; test for missing tools, stranded equipment, loss of routes, solo failure recovery and valid extraction. Test actual player traversal across representative seeds. A bounded plan validator must report unresolved rather than assume success.
- Meaningful diversity: report distinct typed topologies, route counts, objective combinations, infrastructure patterns, hazard-source combinations, item trait distributions and normalized feature distances. Compare near duplicates and actual playtest decisions; distinguish mechanical differences from cosmetic hashes. Set numerical diversity thresholds only after a baseline is measured.
- Simulation: deterministic command replay for the modeled rules; unit tests for conservation, invalid graphs, out-of-range values, resource exhaustion, cascades, recovery and prolonged randomized scenarios. Record tick cost and state bounds.
- Networking/physics: standalone 2-player and 4-player tests; late join, reconnect, contested ownership, disconnect while holding, runtime snapshot recovery, latency/jitter/loss tests; report achieved impairment and any insufficient traffic. Test normal aim/input, collision, solo movement and Windows separately from Linux CI.
- Performance: record build, generator, frame and simulation times, memory, entity/debris counts and network rates on named configurations. Set a measured budget before broadening population or destruction; do not assert target-hardware performance from CI alone.
- Playability: representative human or scripted traversal, then human observations of clarity, tension, cooperation and meaningful choice. No automatic claim that seed counts equal fun. Preserve PASS/FAIL/NOT RUN per criterion with exact commit, version, configuration and logs/artifacts.

## 7. Ownership and handoff protocol

**Sol:** own profile schema/calibration and coverage registry, pure C# facility command boundary, electrical/fluid/ventilation graphs, bounded failure propagation, mission solvability and campaign rules, deterministic tests and integration review. Start with P01-M04-T01/T02 or their current equivalents; deliver one working mechanism first. Publish minimal read-only interfaces before Claude consumes them.

**Claude:** own procedural layout/catalog and Unity-facing assembly, traversal, manifest handshake, player interaction, grabbables, entity behaviors, physical damage/destruction, runtime presentation and local Unity validation. Reuse Sol's contracts and do not create a competing profile or simulation framework. Prioritize ongoing Gate A and walkable generated facility; defer breadth until it is tested.

Both agents: first locate latest authoritative vault including open PRs, read `Vault/00_Index.md`, `CurrentStatus.md`, `Architecture.md`, `Decisions.md`, `ProcGen.md` and relevant handoffs; verify live heads and active assignments. Use separate feature branches/worktrees and coordinated integration candidates. Never overwrite another agent or merge without appropriate review. If an interface or manifest needs a change, propose a versioned contract and coordinate first. Use existing authorized CI and dependencies, keep credentials out of source/logs/vault. If Windows access is unavailable, use hosted CI where appropriate and report Windows NOT RUN.

At each substantial milestone and at final handoff, fetch latest vault, reconcile concurrent edits, record exact commits, tests, evidence, ownership, decisions, coverage, blockers and next task. Add a linked `Vault/ProcGenProfile.md` note or an appropriate existing note, keep canonical profile in code/config and link it from vault; update index/status/architecture/decisions as applicable. Deliver documentation changes through a dedicated branch or coordinated draft PR. If unable to push, supply actual patch plus Markdown changes. No feature is handed off without a durable continuation point.

## 8. Complete owner preference registry

The following rows preserve every owner-selected rating. The implementation interpretations are proposed technical mappings; hard constraints take precedence over preference ratings. No entry indicates a feature is already implemented.

### Overall generation (7 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| Procedural variety (`procedural_variety`) | 10/10 | variety | Maximize meaningful combinations across compatible generation layers; measure play differences, not hashes alone. |
| Procedural vs. handcrafted content (`procedural_content`) | 8/10 | mix | Favor algorithmic assembly of authored modules, rules and assets; retain authored onboarding, identity and curated landmarks. |
| Unpredictability between missions (`mission_unpredictability`) | 9/10 | variation | Vary initial conditions, event schedules, objectives and routes while retaining readable clues and fair rules. |
| Rare and unusual combinations (`rare_combinations`) | 8/10 | variety | Enable surprising compatible cross-layer combinations through a bounded rarity budget; do not make rare events routine. |
| Difficulty variation (`difficulty_variation`) | 8/10 | spread | Broaden the difficulty distribution around the selected campaign tier; do not raise the average difficulty automatically. |
| Emergent gameplay (`emergent_gameplay`) | 10/10 | depth | Prioritize causal interactions, player choices and multiple recovery paths over scripted sequences. |
| Realism of generated environments (`environment_realism`) | 8/10 | coherence | Favor believable industrial adjacency, scale, access and functional infrastructure over arbitrary decoration. |

### Entities and enemies (12 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| Enemy species variety (`enemy_species_variety`) | 9/10 | variety | Use a broad catalog of distinct functional enemy families; avoid cosmetic-only differences. |
| Enemy population (`enemy_population`) | 4/10 | quantity | Keep active enemy density restrained; scale by area, difficulty and crew size, with host-side caps. |
| Procedural creature appearance (`creature_appearance`) | 8/10 | variation | Combine compatible authored rigs, silhouettes, materials and bounded morphs; preserve recognizable threat cues. |
| Individual creature traits (`individual_traits`) | 9/10 | variation | Vary senses, aggression, speed, patience and weaknesses within family-specific bounds. |
| Intelligence and behavior variation (`behavior_variation`) | 9/10 | variation | Combine validated perception, pursuit, ambush, retreat and response policies; preserve learnable behavior. |
| Enemy abilities and mutations (`enemy_abilities`) | 8/10 | variety | Compose compatible ability modules with counterplay, cooldowns and a threat budget; reject impossible combinations. |
| Enemy spawn location variation (`enemy_spawn_variation`) | 9/10 | variation | Select reachable, suitable spawn regions based on ecology, visibility, distance and threat budget. |
| Enemy group composition (`enemy_groups`) | 6/10 | variation | Permit occasional compatible group combinations; do not override the low population target. |
| Rare and boss entities (`rare_boss_entities`) | 4/10 | frequency | Keep major encounters uncommon and telegraphed, with distinct counterplay and optional routes when appropriate. |
| Mimicry and deception (`mimicry_deception`) | 8/10 | depth | Use bounded imitation of sounds, behavior and signals with discoverable inconsistencies; no required deception of accessibility or system UI. |
| Neutral and passive entities (`passive_entities`) | 3/10 | quantity | Include occasional non-hostile entities; avoid crowding the industrial atmosphere. |
| Interactions between entities (`entity_interactions`) | 8/10 | depth | Enable selected compatible reactions such as avoidance, competition, distraction or pursuit, bounded by performance. |

### World and facility generation (14 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| World and region variety (`region_variety`) | 9/10 | variety | Generate distinct region identities and facility pools on demand; no requirement for infinite physical streaming. |
| Biome and environment variety (`biome_variety`) | 8/10 | variety | Use coherent environmental profiles that affect architecture, weather, equipment and hazard eligibility. |
| Facility types (`facility_types`) | 10/10 | variety | Expand data-driven facility archetypes with different topology, function and mission opportunities. |
| Facility size variation (`facility_size_variation`) | 8/10 | spread | Vary footprint and exploration scale within mission, performance and travel-time budgets. |
| Number of floors (`floor_count`) | 7/10 | quantity | Favor multi-level facilities within reachable stair, elevator or ramp constraints; tune count by archetype. |
| Room shape variation (`room_shapes`) | 9/10 | variety | Support modular nonrectangular, irregular and multi-cell room shapes when collision and navigation are proven. |
| Room purpose variety (`room_purposes`) | 10/10 | variety | Create many functional room archetypes with associated equipment, access and mission roles. |
| Corridors and branching pathways (`corridor_branching`) | 9/10 | depth | Favor branches, loops and junctions with bounded dead ends and clear route readability. |
| Alternative routes and shortcuts (`alternative_routes`) | 8/10 | availability | Provide meaningful alternate routes where suitable; avoid cosmetic duplicates and mandatory deadlocks. |
| Verticality and elevation changes (`verticality`) | 9/10 | depth | Use mezzanines, shafts, ramps, stairs and elevation changes with validated traversal and clearance. |
| Secret rooms and hidden areas (`secret_areas`) | 4/10 | frequency | Keep optional hidden areas occasional; never require secrets for core extraction. |
| Landmarks and recognizable structures (`landmarks`) | 7/10 | availability | Place memorable navigation anchors and functionally identifiable rooms without excessive repetition. |
| Exterior environments (`exterior_environments`) | 7/10 | availability | Allow outdoor approaches, yards and exposed connectors when appropriate to region and mission. |
| Underground environments (`underground_environments`) | 8/10 | availability | Favor subterranean sections in suitable facility archetypes; avoid forcing them into every map. |

### Engineering and infrastructure (13 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| Electrical network variation (`electrical_variation`) | 9/10 | variety | Generate feasible source, bus, protection and load graphs with alternative routing possibilities. |
| Fluid and coolant network variation (`fluid_variation`) | 10/10 | variety | Maximize valid pump, pipe, valve, tank and cooling graph combinations with explicit conservation. |
| Ventilation network variation (`ventilation_variation`) | 8/10 | variety | Vary zones, duct paths, fans, dampers and dependencies; propagate hazards only by supported paths. |
| Machinery and equipment variety (`machinery_variety`) | 9/10 | variety | Use parameterized equipment families with distinct functions, ratings and interaction affordances. |
| Equipment placement variation (`equipment_placement`) | 10/10 | variation | Vary placement subject to room function, access, clearance, service connections and stable IDs. |
| Infrastructure dependency complexity (`infrastructure_complexity`) | 9/10 | depth | Link power, fluid and ventilation systems through explicit dependencies, limiting graph complexity by mission tier. |
| Alternative engineering solutions (`engineering_solutions`) | 10/10 | availability | Prefer multiple viable repair, reroute, isolation or recovery plans; require genuinely different consequences. |
| Equipment failure frequency (`failure_frequency`) | 6/10 | frequency | Use moderate-to-high failure opportunities with pacing, warning and difficulty budgets; not continuous breakdown. |
| Failure type variety (`failure_types`) | 10/10 | variety | Expand distinct causal fault classes, including trips, leaks, blockage, degradation and overheating. |
| Cascading failure complexity (`cascade_complexity`) | 9/10 | depth | Enable multi-system propagation and feedback while bounding event rates, numerical state and failure chains. |
| Disaster severity (`disaster_severity`) | 8/10 | intensity | Allow severe consequences with warnings, response windows and recoverable or fair extraction states. |
| Repair method variety (`repair_methods`) | 9/10 | variety | Provide distinct repair, bypass, shutdown, substitution and isolation methods with resource tradeoffs. |
| Environmental hazard variety (`hazard_variety`) | 10/10 | variety | Use a broad catalog of source-linked hazards with explicit propagation, detection and mitigation rules. |

### Loot, tools and physics (12 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| Loot type variety (`loot_types`) | 10/10 | variety | Expand distinct useful, valuable and risky loot families; avoid cosmetic duplicates counted as types. |
| Loot abundance (`loot_abundance`) | 7/10 | quantity | Favor generous discoverable loot within value, spawn, physical-object and extraction budgets. |
| Loot placement variation (`loot_placement`) | 10/10 | variation | Vary placement using room roles, accessibility, loot tables and deterministic substreams. |
| Rare valuable items (`rare_valuables`) | 8/10 | availability | Support desirable high-value rare items and varied discovery opportunities while keeping actual rarity meaningful. |
| Tool and equipment variety (`tool_variety`) | 9/10 | variety | Provide functionally different tools for diagnosis, repair, transport and hazard mitigation. |
| Procedural item characteristics (`item_characteristics`) | 10/10 | variation | Compose compatible condition, value, size, function and physical traits within validated item-family bounds. |
| Item size and shape variation (`item_shape`) | 9/10 | variation | Use modular meshes, dimensions and collider presets with validated handling, clearance and placement. |
| Mass and physical properties (`physical_properties`) | 9/10 | variation | Vary bounded mass, friction, inertia and handling by object family; preserve stable authoritative physics. |
| Fragile and breakable objects (`fragility`) | 8/10 | availability | Favor eligible objects with meaningful damage thresholds and break states; avoid universal brittleness. |
| Destructible environments (`destruction`) | 9/10 | availability | Favor selected destructible modules and pre-authored fracture states with host-authoritative structural changes. |
| Resource scarcity (`resource_scarcity`) | 5/10 | intensity | Use moderate supply pressure while ensuring essential tools or valid alternatives are obtainable. |
| Cooperative carrying opportunities (`cooperative_carrying`) | 8/10 | availability | Favor heavy and awkward optional items that reward teamwork; preserve solo alternatives. |

### Missions and objectives (12 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| Mission type variety (`mission_types`) | 10/10 | variety | Build distinct mission templates driven by facility function and state, not only different labels. |
| Objective variety (`objective_variety`) | 10/10 | variety | Compose engineering, recovery, retrieval, containment and extraction goals with verified prerequisites. |
| Number of objectives (`objective_count`) | 6/10 | quantity | Use a manageable number of active goals, scaled by mission length and tier; separate primary and optional goals. |
| Optional objectives (`optional_objectives`) | 8/10 | availability | Offer meaningful optional risks, rewards and discoveries; do not make them hidden requirements. |
| Alternative completion methods (`alternative_completion`) | 10/10 | availability | Favor objectives with multiple feasible completion plans and consequential tradeoffs. |
| Mission duration variation (`mission_duration`) | 7/10 | spread | Vary route scale, objective complexity and event timing within declared session-length bands. |
| Unexpected complications (`complications`) | 9/10 | variation | Introduce compatible changing conditions with warning and counterplay; preserve solvability after changes. |
| Extraction location variation (`extraction_location`) | 8/10 | variation | Choose valid accessible extraction sites and routes; communicate changes to players. |
| Extraction condition variation (`extraction_conditions`) | 8/10 | variety | Vary extraction prerequisites, equipment condition and timing without creating unavoidable deadlocks. |
| Time pressure (`time_pressure`) | 6/10 | intensity | Use moderate deadlines, surge forecasts and urgency; avoid constant countdowns. |
| Risk and reward variation (`risk_reward`) | 10/10 | variation | Create diverse meaningful tradeoffs among payout, equipment, time, danger and optional goals. |
| Multiple mission endings (`mission_endings`) | 8/10 | variety | Support success, partial success, abandonment, loss and consequence variants according to actual state. |

### Horror and dynamic events (11 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| Random encounter frequency (`encounter_frequency`) | 6/10 | frequency | Use moderately frequent encounter opportunities and quiet intervals; actual spawns obey population and threat limits. |
| Dynamic event variety (`event_variety`) | 10/10 | variety | Compose many compatible state-driven and seeded events with distinct consequences. |
| Psychological horror (`psychological_horror`) | 8/10 | intensity | Favor uncertainty, atmosphere, misleading cues and anticipation without relying on constant attacks. |
| Environmental storytelling (`environmental_storytelling`) | 8/10 | variety | Generate coherent evidence of previous incidents using authored fragments and facility state. |
| Unexplained anomalies (`anomalies`) | 7/10 | availability | Include unusual but bounded phenomena with consistent hidden rules and discoverable counterplay. |
| Sudden scares (`sudden_scares`) | 3/10 | frequency | Use jump scares sparingly; apply cooldowns and accessibility controls. |
| Slow-building tension (`slow_tension`) | 9/10 | intensity | Favor pacing curves with quiet periods, warning signs, escalation and release. |
| False alarms and misleading signals (`false_alarms`) | 8/10 | availability | Allow convincing but diagnosable in-world false signals; retain trustworthy accessibility and system messaging. |
| Unexpected equipment behavior (`unexpected_equipment`) | 8/10 | variation | Use intermittent faults and state-dependent behavior with inspectable causes rather than arbitrary rule changes. |
| Safe area unpredictability (`safe_area_variation`) | 7/10 | variation | Allow some perceived refuges to become compromised with warnings; preserve clearly defined guaranteed safe contexts. |
| Rare catastrophic events (`catastrophic_events`) | 5/10 | frequency | Permit occasional major disasters within campaign and mission budgets; require clear escalation and fair escape or loss rules. |

### Visuals, atmosphere and audio (13 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| Interior decoration variety (`interior_decoration`) | 9/10 | variety | Assemble compatible authored prop sets according to room role, wear and clearance budgets. |
| Architectural style variation (`architectural_style`) | 8/10 | variety | Use coherent facility-specific modular kits with shared sockets and readable industrial function. |
| Materials and textures (`materials_textures`) | 8/10 | variation | Use parameterized material families, decals and texture variants with performance limits. |
| Color palette variation (`color_palette`) | 7/10 | variation | Vary palette by region and room type; preserve safety-sign contrast and equipment semantics. |
| Lighting configurations (`lighting_configs`) | 9/10 | variation | Vary fixture layouts, circuits and lighting states according to power and room purpose. |
| Darkness and visibility variation (`visibility`) | 8/10 | variation | Vary visibility with bounded minimum readability, navigation cues and accessibility options. |
| Rust, damage and deterioration (`deterioration`) | 9/10 | variation | Drive wear, corrosion and damage details from coherent facility history and state. |
| Fog and atmospheric effects (`fog`) | 7/10 | intensity | Vary fog, steam and airborne effects subject to visibility, hazard and GPU budgets. |
| Weather conditions (`weather`) | 7/10 | variation | Use region-appropriate weather, with relevant gameplay effects only where supported. |
| Ambient sound variation (`ambient_audio`) | 9/10 | variation | Layer authored ambient loops and events according to zone, facility state and seeded schedules. |
| Procedural machinery sounds (`machinery_audio`) | 8/10 | variation | Parameterize authored or synthesized loops using load, speed, damage and operating state. |
| Music and audio event variation (`music_events`) | 8/10 | variation | Use adaptive music states and bounded event selection; license assets and avoid audio masking critical cues. |
| Signs, labels and environmental details (`signage_details`) | 9/10 | variation | Generate consistent room IDs, direction signs, equipment labels and contextual details from stable data. |

### Economy and progression (10 settings)

| Setting / ID | Score | Kind | Proposed implementation meaning |
|---|---:|---|---|
| Shop inventory variation (`shop_inventory`) | 8/10 | variation | Vary available offers by campaign seed, region, tier and stock constraints; protect essential progression. |
| Item price variation (`item_prices`) | 8/10 | spread | Vary prices within bounded economy bands; prevent exploits, arbitrary inflation and inaccessible essentials. |
| Contract variety (`contract_variety`) | 9/10 | variety | Compose contracts from achievable mission templates, regional conditions and progression. |
| Mission reward variation (`mission_rewards`) | 8/10 | spread | Vary payouts and bonuses according to actual risk, objectives, performance and difficulty budgets. |
| Upgrade availability variation (`upgrade_availability`) | 7/10 | variation | Vary upgrade offers while ensuring critical unlocks and viable long-term progression. |
| Region progression variation (`region_progression`) | 8/10 | variation | Vary region unlock paths and facility availability while maintaining achievable progression. |
| Persistent world consequences (`persistent_consequences`) | 9/10 | depth | Persist authoritative mission outcomes, changes, damage and economy state with versioned saves. |
| Discoverable lore variation (`lore_variety`) | 8/10 | variety | Distribute authored lore fragments and contextual incident records coherently without contradicting canon. |
| Rare long-term discoveries (`rare_discoveries`) | 8/10 | variety | Provide diverse rare discoveries across campaigns; gate rarity separately to preserve surprise. |
| Campaign event variety (`campaign_events`) | 9/10 | variety | Compose distinct longer-term events from regional state, previous outcomes and seeded schedules. |

## 9. Source and limitations

Source: the owner's 104 slider selections in the Containment Shift conversation dated December 17, 2026. This specification preserves their values; exact numerical calibration, implementation staging and test targets are proposed design decisions. No live repository changes, Unity tests, or feature implementations were performed while authoring this document. Agents must verify live repository state and integrate this profile through the existing workflow.
