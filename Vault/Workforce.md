---
title: Local AI Workforce 2.0
project: Containment Shift
updated: 2026-12-17
owner: Claude (claude/local-workforce-v2)
---

# Local AI Workforce 2.0

**Status (2026-12-17 22:50 PT): Steps 1-2 inspection and backup done. Nothing installed, retired or tested yet. Next: Step 3 (official Blender MCP).**

## What was done (2026-12-17 ~20:50 PT)
- Step 0 done: vault read from `sol/vault-procgen-profile-cooling` (newest copy; `main` has no Vault). Open PRs seen: #3-#16, all draft except #3. PR #4 (`feat/local-workforce-20261030`) is the old workforce: Windows `.cmd` installers, `workforce-runtime.yml`, `AGENT_HANDOFF.md`. Not yet inspected on the laptop.
- Laptop identified by the desktop app as `wyatts-laptop`, Windows x64. Hardware (RTX 5070 Ti, VRAM, RAM, disk) NOT verified.

## Access method now working
- Desktop folder `Desktop\ContainmentShift-Workforce2` is connected (file read/write only; `device_bash` is a Linux VM, not Windows).
- Windows commands run only via scripts I write into that folder and launch by double-clicking in File Explorer (user granted click-only Explorer/PowerShell access). Output is read back from `reports\`.

## Step 1 findings (verified by `Inspect-System.ps1`, 2026-12-17 22:32 PT)
- Windows 11 Home build 26300; Acer Predator PHN16S-71; Core Ultra 9 275HX; RAM 31.4 GB (15.8 GB free); C: 264 GB free.
- GPU: RTX 5070 Ti Laptop, **12,227 MiB VRAM** (not 16 GB), 9.6 GB free at idle, driver 610.91.
- Ollama 0.40.23 at `%LOCALAPPDATA%\Programs\Ollama`; API answers on 127.0.0.1:11434 but the listener is `::` (all interfaces). To be restricted to localhost. Models: qwen3.5:9b, qwen2.5-coder:14b, qwen2.5:7b, qwen3:8b, gemma4:26b, gemma4:26b-a4b-it-qat, plus old `containment-*` derived models (not removed).
- Blender 5.3 at `C:\Program Files\Blender Foundation\Blender 5.3`; config dir `%APPDATA%\Blender Foundation\Blender\5.3`.
- Python 3.15.2, Git 2.56, uv 0.13.6, Node 26.13, gh 2.103; Unity Hub with Editor 6000.6.7f1. Claude Desktop is the MSIX build 19.39161.1; Claude Code CLI not on PATH (`~/.claude` exists).
- `ContainmentShift-Blender-MCP-Setup.zip` not found in Downloads, Desktop or Documents (depth 3).

## Step 2: old workforce (PR #4) inventory and backup
- Components: git worktree `Documents\ContainmentShift-Workforce` (linked to `Documents\ContainmentShift-Unity`, do not delete), its `.workforce` state, `tools\workforce` scripts, `%LOCALAPPDATA%\ContainmentShiftWorkforce` (installation.json, setup.log), six desktop shortcuts in `Desktop\Unity`, derived Ollama models.
- Separate older agent `%LOCALAPPDATA%\ContainmentShiftAgent` and `Documents\ContainmentShift-AI-Playable` left untouched.
- No old workforce processes or scheduled tasks were running. Nothing stopped or removed.
- Backup: `Desktop\ContainmentShift-Workforce2\backups\old-workforce-20261217-2240` (136 files, 1.8 MB, sha256 list alongside). Rollback = nothing changed yet.

## Open blockers
- The official Blender Lab setup pages (blender.org/lab/mcp-server, projects.blender.org wiki) cannot be fetched by this session's web tool (robots disallowed). Install steps must come from the owner or the browser, not guesses.
## Not yet done
Steps 1-17 except Step 0. Acceptance tests: all NOT RUN.
