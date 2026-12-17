---
title: Current Status
project: Containment Shift
updated: 2026-12-17
task: P01-M01-T04
---

# Current Status

**P01-M01-T04 · Windows Annex movement and session controls · Pending Windows run**

- The saved Annex scene and player prefab are in [session-controls PR #6](https://github.com/whkoerner/Containment-Shift/pull/6). Last verified PR head: `2dd4eac219d772921af3ba9f27724aae6f4026bb`. Check the live head before building.
- [Linux run 50157693180](https://github.com/whkoerner/Containment-Shift/actions/runs/50157693180) passed at `c77fe225df15b80339b4f3d7f2204a4655688ee9`. The two processes started and joined, each owner moved, the host observed the client's movement, Escape suppressed client movement, and the client disconnected and rejoined. Resume and full host restart still need runtime evidence.
- No matching Windows artifact or Windows playtest runner was available during the hosted check. The next step is a fresh local Codex session on a Windows desktop with the pinned Unity Editor, activated through Unity Hub.
- Build the saved scene and launch two separate Windows players. Check Host/Join, each owner's movement after Join, Escape suppressing movement, Resume restoring it, and disconnecting both players before hosting and joining a fresh session. Keep the exact SHA, expected and actual results, and separate host/client logs.
- Windows validation owns reproduced movement and session blockers. The networked door is a separate task, P01-M03-T06. Flag any changed shared contract in the handoff.

See the [active queue](../docs/CURRENT_TASKS.md), [test plan](../docs/TEST_PLAN.md), and [evidence record](../docs/TEST_RESULTS.md). See [[Architecture]] and [[Decisions]] for the current contracts.
