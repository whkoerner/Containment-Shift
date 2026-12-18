# Door validation tooling (P01-M03-T06) — **NOT RUN yet**

Nothing here has been executed. It was written and compile-checked against stub APIs only (no Unity Editor, no
PowerShell available where it was written). Expect first-run fixes; report each as a defect, not a pass.

## What exists

| Piece | Role |
|---|---|
| `tools/validation/Invoke-DoorValidation.ps1` | One command: EditMode tests, build, scripted runs, judge logs, write `summary.md` and `results.json` with PASS / FAIL / NOT RUN. Windows PowerShell 5.1. |
| `Door/Editor/DoorValidationBuild.cs` | Batch build of the door test scene with the `CS_DOOR_AUTOMATION` symbol. |
| `Door/Automation/DoorTestAutomation.cs` | Scripted host/client roles. Exists **only** when `CS_DOOR_AUTOMATION` is defined, so it is absent from the normal project compile and from any release build. |

## Run (clean worktree of the door branch, no Editor open on it)

```powershell
.\tools\validation\Invoke-DoorValidation.ps1 -Players 2      # or 4
.\tools\validation\Invoke-DoorValidation.ps1 -Players 2 -Windowed -SkipEditMode   # visible windows for screenshots
```

Scenarios: `basic` (host toggle, client toggle, one simultaneous press each, range rejection, obstruction rejection,
restart reset) and `latejoin` (door opened before the client connects; checks state and that the pose snaps).
With `-Players 3|4`, extra clients run `observer` and must see the final revision.

## Deterministic, and what is not

- Roles wait on replicated door revisions, not on fixed sleeps. The simultaneous test presses at about the same moment on
  both peers; exactly one press must apply (final revision 3). A hiccup longer than the 0.35 s cooldown can make both
  apply (revision 4): rerun once before calling it a defect.
- Scripted presses call `RequestToggle()` directly. **Manual:** aim prompt, E key, corner readout, both windows showing the
  same door pose (screenshot each), Escape/Resume near the door.
- Impaired-network behavior is not automated.
- If `BuildPlayerOptions.extraScriptingDefines` is rejected by the Editor, set `CS_DOOR_AUTOMATION` in Player Settings
  for the throwaway worktree instead.

## Impaired network (no install, tested only against a UDP echo, not against NGO)

`UnityTransport.SetDebugSimulatorParameters` is a no-op in NGO 2.13.3 (marked obsolete in its source), so
`tools/validation/udp_impair.py` is a stdlib-only loopback proxy instead. Needs Python 3 on the machine; check with `python --version`.
Verified here against a plain UDP echo only: 50 ms one-way delay gave a ~102 ms median round trip with 0 loss; a 20% per-direction
loss run dropped packets as expected. The stall option and any behavior with real NGO traffic are NOT RUN.

```powershell
python tools\validation\udp_impair.py --listen 7778 --target 7777 --delay-ms 50 --jitter-ms 10 --loss-pct 1 --seed 1
# host: -csDoorPort 7777   client: -csDoorPort 7778   (one proxy and port per client = per-client impairment)
```
Delay and jitter are one-way and applied in both directions. Gate A profiles: 100 ms RTT = `--delay-ms 50`; 200 ms RTT = `--delay-ms 100`.
The runner script does not launch the proxy yet; start it by hand.

## Network profiles (all SIMULATED LOCAL; none is a real-network result)
`-Profile` on the runner starts one proxy per client and cross-checks it two ways: the proxy's own stats file
(`<client>.proxy.json`: packets carried, measured added delay, observed loss) and the round trip the game measures through the
transport (`[DoorTest] NET_SUMMARY`). One-way values; RTT is about twice the delay.

| Profile | One-way delay | Jitter (+-) | Loss | Approx RTT |
|---|---|---|---|---|
| none | direct loopback, no proxy | | | <1 ms |
| baseline | 0 | 0 | 0% | proxy control |
| moderate | 50 ms | 20 ms | 1% | ~100 ms |
| high | 100 ms | 40 ms | 3% | ~200 ms |
| jitter | 25 ms | 20 ms | 0% | ~50 ms |
| loss | 0 | 0 | 5% | <1 ms |

Gate A's 500 ms stall profile is supported by the proxy (`--stall-after`, `--stall-ms`) but not wired into the runner. NOT RUN.
`python tools/validation/test_udp_impair.py` is the proxy's own regression test (3 tests, passed in the sandbox against a UDP echo, about 40 s).
Status of everything on real Unity Transport traffic: NOT RUN.
