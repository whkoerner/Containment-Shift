---
title: Local AI Workforce 2.0
project: Containment Shift
updated: 2026-12-17
owner: Claude (claude/local-workforce-v2)
---

# Local AI Workforce 2.0

**Status: BLOCKED at milestone 1 (installation). Nothing has been installed, retired or tested.**

## What was done (2026-12-17 ~20:50 PT)
- Step 0 done: vault read from `sol/vault-procgen-profile-cooling` (newest copy; `main` has no Vault). Open PRs seen: #3-#16, all draft except #3. PR #4 (`feat/local-workforce-20261030`) is the old workforce: Windows `.cmd` installers, `workforce-runtime.yml`, `AGENT_HANDOFF.md`. Not yet inspected on the laptop.
- Laptop identified by the desktop app as `wyatts-laptop`, Windows x64. Hardware (RTX 5070 Ti, VRAM, RAM, disk) NOT verified.

## Blocker (exact)
- This session has no command execution on the Windows host. `device_bash` is a Linux VM, and no folders are connected. Computer use grants PowerShell, Terminal and File Explorer at click-only tier (no typing), so no installs, Blender, Ollama or MCP commands can be run or verified.
- No Remote Control folder is offered for this chat.
- Nothing was simulated in a cloud sandbox.

## Continuation step
Open this chat in the Claude desktop app on the laptop and choose "Add folder" from the + menu (a folder such as `ContainmentShift-Workforce2`). That links `device_bash` to the machine. Then resume at STEP 1 (inspect), STEP 2 (backup old workforce), STEP 3 (official Blender MCP).

## Not yet done
Steps 1-17 except Step 0. Acceptance tests: all NOT RUN.
