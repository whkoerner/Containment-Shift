# Phase 2: Asset Studio responsiveness (sandbox headless Chrome; NOT Windows hardware)

`python tests/test_studio_ui_browser.py` runs the real Studio server and task DB in headless Chrome (Playwright). 7 tests pass:
six rapid real mouse clicks -> exactly one request, busy spinner shown, acknowledgement under 1 s, result shown ("Done: ... (0.9 s)"); server 500 -> "Failed: ... boom" and the button works again; unreachable server explained;
disabled worker buttons carry a reason (tooltip); `/api/progress` built from real `status.json` + task history + attempts index (measured % only when ComfyUI reports it, otherwise an indeterminate bar plus attempts finished of budget); warnings extracted from the worker log; Cancel only for the running task.
Cancel (`control/CANCEL`) is honoured by the ComfyUI production loop between and during generations and keeps candidates; this worker-side cancel path is unit-level only so far (not run against a real generation on the laptop).
Screenshot: `progress_panel.png` (seeded data, not a live job).
