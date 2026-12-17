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
