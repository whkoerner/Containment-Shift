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

See [[Architecture]] for the current contracts and [[CurrentStatus]] for the next validation.
