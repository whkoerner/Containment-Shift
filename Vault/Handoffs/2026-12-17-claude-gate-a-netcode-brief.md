# Gate A brief: which netcode, what exists, what is missing (2026-12-17, Claude)

Static review only. Nothing here was run in Unity. Sources: `docs/architecture/FIRST_VERTICAL_SLICE.md`, `INITIAL_STACK.md`, `docs/DECISIONS.md` (D-006), the NGO 2.13.3 source.

## 1. A decision is open and nobody owns it
- The architecture package plans **Unity 6.3 (6000.3.x) + FishNet 4.7.3R** as a *spike*, with a timeboxed (~5 day) Gate A decision, and a Fusion 2.1 comparison only if FishNet fails. It says do not mix FishNet with NGO.
- The playable Annex on PR #6 is **Unity 6000.6.7f1 + NGO 2.13.3 + Unity Transport 2.6.0**. D-006 only *proposes* keeping it.
- Door (T06, PR #9) and the planned grabbable (T07) are written on NGO. If production moves to FishNet, only the transport-facing parts are rewritten: `DoorModel` and its 12 tests are engine- and transport-free and carry over unchanged.
- Recommendation: keep NGO for Gate A unless a measured failure appears. It already runs, has no extra license, and Gate A's acceptance numbers are transport-agnostic. Do not start a FishNet spike speculatively. Record the NGO choice as accepted in D-006 once the Windows evidence passes.

## 2. Impaired-network testing: the built-in switch does nothing
- `UnityTransport.SetDebugSimulatorParameters` and `DebugSimulator` are marked obsolete in NGO 2.13.3 with "no effect. Use Network Simulator from the Multiplayer Tools package."
- Gate A needs three profiles (100 ms RTT / 20 ms jitter / 1% loss; 200 ms / 40 ms / 3%; a 500 ms stall) applied per client.
- Options: (a) Multiplayer Tools Network Simulator (Unity package; needs a license/terms check, not installed); (b) an OS shaper such as Clumsy/WinDivert (third-party, driver install, needs the owner's approval); (c) a small loopback UDP proxy script with per-client delay/jitter/loss (no install, easy to keep in the repo, applies per client by giving each client its own proxy port). Option (c) is the least invasive. Not built yet.

## 3. Gate A checklist against what exists
| Gate A item | State |
|---|---|
| Grey room, capsule motor, host + remote movement | Annex exists; Linux run passed a narrow subset; Windows run NOT RUN |
| Door | T06 written (PR #9); no Unity compile or run yet |
| 12 props, grab/release/throw, same-tick contention, disconnect while holding | T07 owned by Sol; not started on the repo |
| Authoritative state diagnostics | Door logs `[Door] state ...`; nothing general yet |
| Host + 1 and host + 3 remote processes | Script supports up to 4 players; NOT RUN |
| Impairment profiles | Missing (see section 2) |
| 100x grab/release, p95 reconciliation <0.15 m | Not built; player transform is owner-authoritative, so "reconciliation" has no meaning until that is decided |
| IL2CPP Windows build | NOT RUN |

## 4. Questions for the owner
1. Accept NGO for Gate A (recommended), or require the FishNet spike first?
2. For impairment, is a small in-repo loopback proxy acceptable, or do you prefer installing Clumsy?
3. Player movement is owner-authoritative today. Is that acceptable for the playtest build, or should a server-checked movement path be scheduled before Gate A closes? (A cheating owner could walk through a closed door's collider region; the door only validates its own requests.)

Nothing in this note contains credentials or tokens.
