# Containment Shift • First-game design handoff

**Player promise.** Build the plumbing between two dimensions with your friends. You get a warning, lay a route for the incoming disaster, test it, then stand inside the factory as your design takes the hit. The interesting question after a failure is “Where did we send it?”

**Audience and format.** First-person PC engineering horror for one to four players. A beginner can carry a tank or turn a labeled valve. An experienced crew can predict a cascade, exploit it and bring home an extra paycheck. Funny stories should come from choices everyone can see. The facility takes its work seriously.

## How to use this document

| Status | What an agent should take from it |
| --- | --- |
| Chosen direction | Physical co-op construction, interdimensional load routed into rooms, natural-disaster-like surges, optional threats, a crew economy and a larger connected universe. Solo viability and visible cause and effect run through all of these. |
| First implementation proposal | The Undertow contract, two overlapping room layers, limited ports, one portable tank, shared Shuntmarks, a splitter versus a long hose. Use these as testable defaults. Numbers, art treatments and the lease schedule are tuning proposals. |
| Verified state | This is design documentation. The audited Annex contains a movement/network graybox and machinery placeholders. The loop below still needs implementation and human playtesting. |
| Longer horizon | More disasters, seeded layouts, bounded destruction, reactive entities, post-death roles, a personal campaign and other perspectives. A new mechanic earns a place by improving the shared shift. |

The [task catalog](../PROJECT_EXECUTION_PLAN.md) owns task IDs and verification. The [architecture slice](../architecture/FIRST_VERTICAL_SLICE.md) describes the wider engineering targets. This document supplies the player-facing design for those capabilities.

## What players see and hear

![Annex blockout reference showing the same bay in two layers, a shared coupler, reservoir, sale tank and lift.](art/annex-routing.svg)

Use an aging municipal pump annex. Choose waist-high valves, braced overhead pipes, chipped enamel labels, bolted inspection glass and a freight lift big enough to wheel a tank inside. Human scale matters. From the lift, a player should be able to point out the forecast gauge, the outlet hose and the distant destination. Give the worker visible gloves, sleeves and boots. Crewmates have a readable silhouette even with a tank between them and the camera.

| At a glance | Proposed art and sound treatment |
| --- | --- |
| Work layer | Warm utility lamps, painted steel, solid stripes and stamped port letters. Resting machinery ticks irregularly. |
| Other layer | The same structural columns, a different room function, cool light, paired stripes and a quieter delayed version of the room tone. View through an inspection window or hold a layer overlay. Keep the same camera orientation. |
| Flow and pressure | An arrow band travels along the actual connected pipe. Needle position and labeled gauge bands show margin. Increasing valve chatter follows rising load. Give every color a shape, label or line pattern. |
| Failure | Telegraph the actual weak link through gauge movement, joint vibration and a directional sound before one local effect, such as a slipping hose or wash jets pushing a cart. Nearby voice cues must stay intelligible. |
| Score | Let pump rhythms become a pulse as the forecast arrives. Reserve the full musical phrase for a crew-earned release or extraction. Leave space for silence and ambiguous sounds between incidents. |

## Play one contract • The Undertow

1. **At dispatch**, see the base fee, surge forecast, lift objective and crew balance. Basic equipment makes a safe route possible. Choose one optional tool the crew can afford.
2. **Survey both layers.** The lift and wash bay occupy the work floor. The corresponding space across the phase boundary contains a reservoir. Players find port labels on the actual equipment.
3. **Build a route.** Carry and snap hoses between reachable ports. Turn a branch valve, install a phase coupler or wheel a detachable sale tank into position. A long hose changes what can reach. A splitter changes how many destinations can receive load.
4. **Send a small pulse.** The active flow path animates and its destination gauge rises. A spray in the wrong room is information the crew can act on.
5. **Ride two surges.** The first exposes a weakness. The interval gives the crew time to move a hose or change the split. The second tests the revised design. A safe fixed receiver, a disruptive wash outlet and a profitable portable receiver offer different consequences.
6. **Extract and settle.** Hold the lift through the final surge. Disconnect any sale tank, get it physically aboard and leave. Show the route that failed or held, the contract fee, tank sale, spending and resulting crew balance. A disabled lift with no remaining recovery route must resolve to a clear failed shift.

**Example worth filming.** A new player opens the wash route and accidentally blasts the cart toward the lift. On the next shift somebody lines it up and calls “Open it on three.” Build a consistent interaction that allows both outcomes. In solo, latched valves, a forecast countdown and the buffer interval let one person visit each station. In co-op, jobs emerge from where people are standing.

## Simulation contract

“4D” here means connections across two indexed, overlapping spatial layers. Both views describe one simulated incident. Use a bounded graph of sources, ports, hose edges, splitters, cross-layer couplers, receivers and outlets. A pipe connects only at matching ports. Two pipes drawn across one another or rooms sharing coordinates gain no automatic connection.

Advance the domain on the host or solo authority. The forecast supplies authored load per tick. Edges have throughput limits. Receivers have remaining capacity. Apply valve positions and split ratios, cap accepted flow by throughput and headroom, and retain the outstanding load at its source or upstream buffer. Count load accepted by a receiver, stored upstream and discharged at an outlet exactly once. A blocked branch raises the upstream gauge until a player intervenes or a defined local failure occurs. Surface the resulting cause and location in the incident log. These are game-scaled rules for players to learn.

Start with snap sockets, bounded hose lengths and a visual curve. Keep hose connectivity authoritative even when incidental prop physics varies. Replicate installed edges, valve positions, fill levels, surge phase and objectives. Validate reach, compatibility and single-holder ownership. A late joiner needs a snapshot. A reconnect or double interaction must never install a second copy of one hose or sell the same tank twice. Reuse the existing [facility model design](../architecture/FACILITY_SIMULATION.md).

Introduce the first entity after the two routing choices are fun. A candidate follows the most heavily loaded pipe. Telegraph its choice at the junction and let a short redirected pulse draw it away. Later seeds may change forecast, available routes or which threat appears. Keep behavior learnable, historical clues stable and a named seed reproducible for the same inputs at the discrete simulation level.

## Crew currency • Shuntmarks

![Shuntmark currency glyph](art/shuntmark.svg)

One **Shuntmark** is one unit of company scrip. Workers say “marks.” The mark is a straight pipe with a side branch that bends around the main run and ends in a short ledger stroke. The symbol is an original vector pictogram. Use the supplied SVG as the HUD and receipt reference, with the glyph before an integer amount. Use **SM 220** in plain text, logs and missing-sprite fallback. Screen readers should say “220 Shuntmarks.” Keep load units and payment amounts visually distinct.

| Transaction | Crew rule |
| --- | --- |
| Contract fee | Award once on successful settlement. The basic kit can complete a shift without spending crew funds. |
| Portable tank bonus | Pay for a qualifying filled and disconnected tank present on the lift at successful extraction. Start with a full-tank threshold. Record its stable ID as sold. A fixed reservoir earns no sale. |
| Shop purchase | Spend from one shared integer balance at dispatch. A splitter buys routing flexibility. A longer hose buys reach. Validate funds and apply one debit and one item grant for each accepted purchase. |
| Lease | Proposed run structure: payment after three shifts. Show amount and due shift before spending. For the first economy test, one shift and one payout are sufficient. Decide the lease-failure loop from playtests. |

**Example receipt with placeholder values.** Opening balance SM 220 after tool purchases. Contract fee +200. One tank +100. Balance SM 520. Lease −500. Carry SM 20. Venting safely would leave SM 420, which is SM 80 short. Use this example to test arithmetic and whether players voluntarily redesign a safe route for another SM 100.

## Build order and evidence

Before touching Unity, check the latest branch, project root, editor pin, saved scene and test evidence. The December audit identified [the Annex foundation at 1b11ba0](https://github.com/whkoerner/Containment-Shift/tree/1b11ba01e4d1d9f1e2bf5935f28bddfa3e98095e) on `feat/local-workforce-20261030`. That checkout uses its repository root, Unity **6000.6.7f1**, Netcode for GameObjects **2.13.3**, and `Assets/ContainmentShift/Scenes/Annex_Greybox.unity`. The older prototype on `main` lives under `UnityProject/` and has a different editor pin and architecture history. Verify host, movement, disconnect, rehost and client rejoin on the actual candidate before building on it. Inspect the older local interactions for reusable logic.

| Playable increment | Evidence to collect |
| --- | --- |
| One bay and a test pulse | Connect or disconnect one cross-layer edge. Both players can identify where the pulse went. Changing a valve changes the observed destination on both screens. |
| Forecast and two routes | A solo player completes the shift. Two friends try different solutions on the same setup and explain the failure or success using a physical cue. Verify an overfilled receiver and a recoverable mistake. |
| Extraction and economy | A full tank on the lift pays exactly once. A left-behind tank pays zero. Simultaneous buys never overdraw the wallet. Failed or retried settlement preserves the correct balance. |
| Wider slice | Exercise actual 1–4-player sessions. Add the first entity only when it makes routing decisions more interesting. Observe whether groups swap jobs, replay voluntarily and can understand a short clip without a tutorial. |

**Agent kickoff.** Read this handoff, the current task queue and the live candidate’s instructions. Identify the first unverified dependency. Reuse the existing Unity project, inspect compatible reusable components and record provenance for any imports. Deliver one observable change at a time. Report the exact commit, project folder, scene, real test evidence and one short owner playtest. A build or static check alone does not establish gameplay acceptance.

## World beyond the first game

The law of exchange is real. The company exploits who can be made to receive a burden. Place one optional, discoverable clue in the Annex and let a complete contract stand on its own. A later worker campaign can follow one named lead home to family dinner and a rescue dog. Co-op contracts can occur concurrently at another factory. Owners and neighbors offer future perspectives. Precise sword combat, a transformed coworker bearing structural load and an orchestral campaign climax are longer-term creative options.

<details>
<summary>Development spoilers • Selected lore direction and optional clue</summary>

The selected story thread is **1C / 2B / 3C / revised 4A**. Workers and neighbors built the first unsanctioned rescue link. The utility claimed it and enrolled households through housing assistance. An entity learned to imitate a rescue dog. It wants a person to answer because the modern system treats a live response as readiness to receive a transfer. The original system had separate presence and acceptance controls.

A possible breadcrumb is a kitchen timer retired from transfer training. Its booklet explains why an old unit clicks twice. At the Annex, players can compare the two indicators, reproduce a one-click false acceptance in an isolated diagnostic, then match a work order to an incident log. Each deduction gets inspectable evidence. A dog's fate can vary between future campaign seeds, while the historical role of the two controls stays consistent. The entity's ultimate motive remains open.

</details>
