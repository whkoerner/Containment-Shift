# Handoff: Claude, P01-M03-T06 networked door (2026-12-17)

Status: **code written and statically checked; not yet run in Unity or on Windows.**

## Code
- Branch `claude/annex-networked-door`, 2 commits on PR #6 head `2dd4eac219d772921af3ba9f27724aae6f4026bb`
  (delivered as patch and bundle; not pushed; no draft PR yet, see Blockers).
- Door-only files under `Assets/ContainmentShift/Door/`, plus `tools/validation/` and `docs/door-t06/`.
  No shared Annex file was edited. Proposed shared-file edits are in `docs/door-t06/HANDOFF.md`.

## Design (see Architecture/Decisions to merge)
Host-authoritative door; client sends a request carrying the revision it saw; host validates sender, revision,
cooldown, range and line of sight, then alone writes `NetworkVariable<DoorState>`. Simultaneous presses apply once.

## What actually ran
- Engine-free `DoorModel` rules: 12 NUnit tests under plain .NET: 12 pass.
- Unity-facing code: compiled against hand-written API stubs only (syntax/type check, not Unity).
- Patch applies cleanly to `2dd4eac` with `git am`.

## NOT RUN
Unity compile, Unity EditMode tests, test scene generation, Windows build, two-process runs, late join,
range/obstruction rejection in play, 4 players, impaired network, `Invoke-DoorValidation.ps1` itself, and the whole
P01-M01-T04 Windows baseline.

## Blockers
Cloud session has no laptop folder access (auto mode denied it), computer use not turned on, and no GitHub write access.

## Next
1. Push the branch; open a draft PR against `fix/annex-session-controls`.
2. Run the T04 baseline in its own worktree; then `tools/validation/Invoke-DoorValidation.ps1` in a door worktree.

No credentials, license keys or tokens are recorded here.
