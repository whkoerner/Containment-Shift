# Service routing validation evidence

Linux, .NET SDK 8.0.419, Release, NUnit 3.14. Master seed 1, three default archetypes, `pg-0.2.0`, `content-0.1.0`. Baseline `e003c8c5d4eb7be47e0c3334a97c10837464d597`. The candidate is the implementation and evidence commit in this draft.

| Check | Baseline | Candidate |
|---|---:|---:|
| Engine-free NUnit fixtures | 33 passed | 35 passed |
| Valid generated layouts | 30,000 / 30,000 | 30,000 / 30,000 |
| Fallbacks | 0 | 0 |
| Repeat-generation mismatches | 0 / 3,000 | 0 / 3,000 |
| Manifest round-trip / validation mismatches | 0 / 30,000 | 0 / 30,000 |
| Electrical room-crossing plans for bound missions | No planner | 16,767 / 16,767 |
| Cross-floor primary electrical plans | No planner | 4,804 |
| Alternates independent of the primary room crossings | No planner | 1,397 |

The two 30,000-line sweep hash files compared byte-for-byte equal, including all manifest hashes, room counts and attempt counts. Both files have digest `941021435675e54c6897209c2962535112a053682ec3f20ea2409fb0899259ce`. This includes the existing deterministic geometry, content placement and seed outputs. The separate NUnit suite also exercised the 3,000 committed golden fixtures. The 100- and 1,000-per-archetype sweeps exited 0 and planned 184 and 1,685 electrical routes respectively.

| Archetype | Distinct room graph shapes | Distinct typed topologies | Layouts with loops | Two or more extraction paths |
|---|---:|---:|---:|---:|
| Pump Annex | 8,869 | 9,993 | 6,982 | 66.36% |
| Research Wing | 10,000 | 10,000 | 9,098 | 84.37% |
| Deep Plant | 9,824 | 10,000 | 4,299 | 35.79% |

Each row covers 10,000 layouts and the diversity figures match the baseline. These are graph and geometry measures. They give no evidence of perceived replayability or physical accessibility. The alternate-power count is a lower bound because it uses the chosen primary route.

| Archetype | Coolant missions with a verified solution | Both repair and bypass | Missing equipment | Alternate electrical path |
|---|---:|---:|---:|---:|
| Pump Annex | 7,575 | 4,107 | 2,425 | 1,000 |
| Research Wing | 0 | 0 | 10,000 | 0 |
| Deep Plant | 9,192 | 7,676 | 808 | 397 |

The existing planner requires the pump, valve and gauge in the same room and a separate breaker binding. The default Research Wing catalog has no pump hall in its weights. Every sampled Research Wing layout lacked co-located coolant controls and 1,308 also lacked a breaker. This limits mission eligibility. It was reported separately from generator failures and the existing mission-selection policy was preserved.

| Archetype | Baseline generation p50 / p95 | Candidate generation p50 / p95 |
|---|---:|---:|
| Pump Annex | 0.195 / 0.534 ms | 0.219 / 0.785 ms |
| Research Wing | 0.415 / 0.805 ms | 0.414 / 0.779 ms |
| Deep Plant | 0.261 / 0.477 ms | 0.267 / 0.494 ms |

Generation timings are single-process observations with the routing stage timed separately. They include warm-up and sandbox scheduling variability. Peak memory was not measured. Raw timing and coverage are in [full.json](service-qa/full.json).

## Replay cases

| Archetype and seed | Observation |
|---|---|
| Pump Annex `0x27D05EF9AC3EF76F` | Alternate power path. [Pump Annex SVG](service-qa/full-pump_annex.svg) |
| Pump Annex `0xD8D59A7A46E96BDF` | Primary power path crosses floors. |
| Pump Annex `0xDF32F389B57B679E` | Breaker absent. The sweep records the skip and continues. |
| Deep Plant `0xD8D59A7A46E96BDF` | Alternate power path. [Deep Plant SVG](service-qa/full-deep_plant.svg) |
| Research Wing `0xA96860D51B3AA8F3` | Exact replay passed graph checks and reported absent coolant controls. On Astra's [aisle-clearance candidate](https://github.com/whkoerner/Containment-Shift/pull/23) at `50e86b5`, its separate cell test passed and demonstrated the previously blocking valve preview. |

The new engine-free test exercises each default archetype over 100 cases, including route continuity, actual crossing metadata, deterministic tie breaks under reordered connections, independence from environmental dressing, manifest immutability, and disjoint primary and alternate room crossings. The minimized fixture exercises loss of a primary crossing and a window-only disconnection. Another clean source check overlaid the new source and tests on Astra's `ad27bdec512327077ac9c5547b6b0fa662342491` in a disposable checkout and passed 41/41. This was a source-compatibility run and did not alter Astra's branch.

Unity, multiplayer, the installed Studio and physical service clearances were not run for this change. [Run commands and contracts](SERVICE_ROUTING.md).
