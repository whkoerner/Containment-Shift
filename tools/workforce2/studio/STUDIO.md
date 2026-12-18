# Containment Shift — Asset Studio

A simple Windows app for the Workforce 2.0 production worker. You import ChatGPT concept art, approve it, choose whether to watch Blender, press **Start**, and the local Ollama worker produces models. Claude only reviews finished results.

## Install and launch
1. Run **`Install Asset Studio.cmd`** once (in `Desktop\ContainmentShift-Workforce2`). It checks Python, adds any missing settings to `config.json` (backup in `studio\state\config-backups`) and creates the desktop shortcut **Containment Shift - Asset Studio**. It installs no software.
2. Double-click the desktop shortcut (or `Asset Studio.cmd`). A standalone window opens (Microsoft Edge app window, separate profile; no browser tabs).
3. First launch shows the **Setup check** tab: Ollama, model, Blender, folders, task database, GPU/RAM monitoring.

Closing the window does **not** stop production. The worker is a separate background process; reopening the app shows its real state. The small app server stops by itself 45 minutes after the window is closed (unless automatic Claude reviews are on).

## Normal workflow
1. **Import**: drag in PNG/JPEG/WEBP images, TXT/MD/JSON descriptions, ZIP packages or whole folders, or paste an image copied from ChatGPT (Ctrl+V). Choose how the files relate:
   - *Multiple views of ONE asset* (front/side/rear of one creature) → one concept.
   - *Each image is a DIFFERENT asset* → one concept per image.
   - *Suggest automatically*: groups by folder, then by file name (`pump_front`, `pump_side` → one group). Generic names such as ChatGPT downloads are kept apart; use **Ask Ollama to suggest grouping** or move files between groups by hand.
   Originals are stored byte-for-byte unchanged. WEBP files also get a PNG copy for the model.
2. **Review & approve**: check the artwork and requirements. **Read the artwork with Ollama** shows what the local vision model read (name, category, visible text, dimensions, features, materials, backstory, gameplay purpose, rigging, variations, conflicts). Nothing is applied until you click **Use**. Conflicts are listed, never resolved for you. **Crop / split** cuts a clean reference or a separate concept out of a concept board (the original stays unchanged).
   - **Approve for production**: type the concept ID. The approval is bound to the exact content; editing an approved revision creates a new revision that needs approval again. **Approve selected** asks you to type `APPROVE n`.
   - **Request changes**, **Reject**, **Leave undecided**, **Disposable practice** (never a game asset, no approval needed).
   Importing alone never authorizes production. Earlier preliminary approvals stay preliminary.
3. **Production**: choose a viewing mode and press **Start**.
   - *Live Blender modeling*: a visible Blender window builds each component step by step (parametric assets), with a delay you choose. Validation still runs in a separate clean Blender.
   - *Live Preview* (default): efficient background worker; the page shows the concept art, current stage, renders, Ollama's structured instructions, validation and repairs.
   - *Background production*: for overnight runs; Blender's window never opens.
   **Pause** stops new work at the next safe step. **Safe stop** finishes the current step, keeps all files and returns unfinished work to the queue. **Emergency stop** kills only the workforce's own worker, its Blender jobs and its private Ollama (your own Blender/Unity/Ollama are not touched). The queue supports priority up/down, pause/release single jobs, retry, skip and remove.
4. **Finished models**: each candidate shows front/side/rear/three-quarter renders, dimensions, triangle count, method, time, validation, licence/provenance, the automated comparison and any Claude review. **Open in Blender**, **Open folder**, **Compare**, **Accept**, **Reject**, **Request correction** (plain language, e.g. "more worn", "less shiny"), **Regenerate variation**, or **Creative change → new revision** (needs approval). Accepting never imports anything into Unity.

## Defaults
8 h max runtime · 3 candidate variants · 4 repair attempts · Live Preview · stop when the approved queue is empty (no filler assets) · Claude review interval 60 min. Hardware limits (GPU 83 °C, free RAM 3 GB, VRAM 11.8 GB, free disk 20 GB, optional output-size cap) can be tightened in Settings but not switched off.

## Claude supervisor
The worker never needs Claude. Every interval it writes a review package in `production\supervisor\<date-time>\` (finished candidates, recurring failures, validation, resources). **Enable Claude Supervisor** / **Review now** run the Claude Code CLI (`claude -p`, read-only tools) on the newest package if it is installed and signed in; it uses your normal Claude login and usage limits and never pays for API use. On this laptop the CLI is **not installed**, so packages wait as "awaiting supervisor review" for a Claude session (or you) to read them.

## What the worker can and cannot make (honest limits)
- Parametric families: industrial machinery (pumps, tanks, motors) and modular wall panels.
- Method A: rescale/retint/decimate a matching CC0 library asset (Poly Haven), only when Ollama confirms it is the same kind of object.
- Organic creatures and characters are **not supported**. They are flagged "beyond current worker capabilities", never faked. Image-to-3D (TripoSR) is installed for evaluation but not wired into production.
- Corrections work for parametric candidates; corrections that change the approved overall size or add components require a new concept revision.

## Troubleshooting
| Problem | Fix |
|---|---|
| "app server not reachable" in the header | Double-click the desktop shortcut again. |
| Setup: workforce Ollama not running | Normal: it starts with **Start** or **Read the artwork**. If it fails, check `production\logs\ollama.err.log`. |
| Setup: model not available | Run `ollama pull qwen3.5:9b`, or pick another model in Settings. |
| Worker stays "paused" | Monitor tab shows why (paused by you, GPU temperature, RAM, VRAM, disk or storage limit). It resumes by itself when the condition clears. |
| A task is "blocked" | Read the note: missing category, no approval, approval outdated (content changed), owner rejected, or beyond worker capabilities. |
| Port 8765 already used | Close the other program or set environment variable `STUDIO_PORT`. |
| Undo a settings change | Copy a file back from `studio\state\config-backups\` to `config.json`. |

## Files
`studio\server.py` (app, Python standard library only) · `studio\ui\index.html` (interface) · `Asset Studio.cmd`, `Install-AssetStudio.ps1` · task database `production\tasks.db` (shared with the worker) · status `production\control\status.json` · acceptance test `tests\studio_acceptance_windows.py` (launcher `21 - …`).
