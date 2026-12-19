---
title: Decisions
project: Containment Shift
---

# Decisions

The [canonical decision log](../docs/DECISIONS.md) holds the full rationale, status, and prerequisites. Record decisions there and keep the relevant summary here.

| Decision | Rationale |
|---|---|
| Proposed in D-006. Keep the root-layout Annex on the stack declared by its own project settings and package manifest. | Preserve the demonstrated movement and session behavior while checking the imported stack against the next gameplay gates. The older nested prototype retains its own historical editor and networking proposals. |
| Keep owner-driven avatar movement and host-owned facility state as separate contracts. | The prototype already moves avatars through the local owner. Shared equipment and future pressure state need one authority to resolve contested actions. |
| Keep Unity activation material in approved secret storage. | The repository and vault contain project documentation. Authorized CI workflows consume Actions secrets where configured. Local Windows playtests use the Unity Hub session on the test machine. |
| D-007: NGO stays for Gate A; FishNet deferred (owner, 2026-12-17). | NGO already runs the Annex. Reopen only on a measured Gate A limitation. |
| D-008: Doors, ownership, inventory and damage are host-written; clients send revisioned requests. | One authority resolves contested actions once. Door only so far, NOT RUN. |
| D-009: Owner-driven movement accepted as technical debt. | Fast to build; the host cannot validate it, so it is not production-ready (TD-001). |
| D-010: UDP loopback proxy for impairment, verified per run, labeled simulated. | NGO's simulator is a no-op in 2.13.3. |
| D-011: Procedural generation is manifest-first and deterministic, with versioned seeds (owner directive + Claude, 2026-12-17). | Host manifest is authoritative; separate seed streams keep content additions from rerolling worlds. See [[ProcGen]]. |
| D-013: Grabbables are host-owned bodies with a revisioned holder lease; clients send requests and a look direction only (Claude, 2026-12-17, PR #12). | Only the host moves the body and resolves contests (same host frame: lowest client id); every rejection is sent back explicitly. Verified on Linux CI, not Windows. |
| D-014: Procedural join is regenerate-or-fetch; a fetched manifest is validated before anything is built; an incompatible catalog is refused (Claude, 2026-12-17, PR #13). | Seed sharing alone never decides what a client builds; the host manifest hash does. Wire metadata changes are coordinated with Sol (D-012). |
| D-015 (proposed, PR #16): generator pg-0.2.0 puts stairwell doors on short walls; walkable switchback stairs. | The Unity walk test showed long-wall doors blocked by stair flights. Changes every pg-0.1.0 layout; must be reconciled with PR #14's pinned pg-0.1.0 hashes before either lands. |
| D-016: Keep additional procedural generation and destruction software spending at $0 (owner directive, 2026-12-18). | Existing and commercially permitted free tools remain eligible. Track licenses and the Unity pin before adopting a dependency. |

See [[Architecture]] for the current contracts and [[CurrentStatus]] for the next validation.

## ProcGen profile implementation

The owner JSON imports through schema 1. Runtime schema 2 serializes an immutable rating snapshot. Profile identity is separate from calibration identity and seed derivation. New wire metadata requires a coordinated schema revision with Claude.

The first coolant model uses integer mL/tick and joules above ambient. The closed loop returns coolant and moves losses into a tracked spill. A protected pickup reserve lets players recover from a late response. The overlay version is independent of CSPG 1. See the detailed [canonical decision](../docs/DECISIONS.md#d-012-owner-profile-and-coolant-overlay).

The tests now build the domain and test fixtures as separate .NET assemblies, matching Unity's assembly boundary. The intent-to-station lookup is shared through `CoolingSimulation.TryGetTargetKind`.

## Astra scope · December 18

Keep the local training console and generated regression trials isolated. No protocol changes or Studio scheduler migration. See [[Handoffs/Astra-Field]].


## December 19 · Repeatable Pump Annex candidate

For this candidate, the entry lock serves as preparation and the same generated site resets between shifts. One host settlement charges the shift to the three-shift quota. Successful extraction pays 100 Flux, plus 50 for permanent repair and up to 25 for reduced spillage. Timeout pays zero. A completed quota is reported on the summary and is reset when the host prepares the next contract. The candidate bank survives within a connected session. The proposed Shuntmarks economy, physical tank sales and durable save decisions remain separate in the engineering design.

## D-017 · Career objective and roguelike modes (owner, 2026-12-19)
Record [[CareerCasinoRoguelike]] as approved direction: vehicle goal gated by a fictional-currency casino win, one optional limb-sacrifice retry on loss, post-win free driving, solo and endless roguelike modes. Mechanics and balance remain provisional. No existing work replaced; no runtime implementation yet. See the canonical decision and task catalog.
