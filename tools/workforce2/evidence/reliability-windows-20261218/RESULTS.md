# Real Windows reliability tests — 2026-12-18 (Acer Predator laptop, Windows 11, RTX 5070 Ti, real private Ollama 127.0.0.1:11435, real Blender 5.3.1, real processes)

NOT sandbox tests. Harness: `tests/reliability_windows.py` launched via `9 - Run reliability tests.cmd`. Controlled test sensor values (`control/FAKE_SENSORS.json`) were used for thermal/disk/RAM limits; the GPU was never heated. Real GPU/VRAM/RAM/disk monitoring lines were also verified (T17).

| Item | Result | Run |
|---|---|---|
| 1 worker startup | PASS | run1 |
| 2 pause / 3 resume | PASS / PASS | run1 |
| 4 safe stop (+ unrelated Blender/Ollama survive) | PASS | run1 |
| emergency stop (kills only worker + its children) | PASS | run1, rerun |
| 6 unexpected termination, 7 recovery after restart | PASS (T7 first FAILED: recovery was only in DB history, not the log; worker now logs it; rerun PASS) | run1 -> rerun |
| 8 recovery of interrupted Blender job | PASS | run1, rerun |
| 9 outdated approval rejected, unauthorized rejected, unsupported skipped | PASS | run1 |
| 10 bounded retries (max_repair+1 = 5 generations then failed) | PASS | run1 |
| 11 Blender timeout (kills process, task fails cleanly, no leftover Blender) | FIRST FAILED (WF_BLENDER_TIMEOUT_S override not wired in worker); fixed; PASS | rerun |
| 12 duplicate-production prevention | PASS | run1, rerun |
| 13 max runtime enforced | FIRST FAILED (WF_MAX_HOURS override not wired); fixed; PASS (exit after 30 s) | rerun |
| 14 storage limit / 15 memory limit | PASS / PASS (controlled sensor values; pause then resume) | run1 |
| 16 thermal protection (controlled 90 C sensor) | PASS | run1 |
| 17 GPU monitoring (real RES lines gpu_temp/vram/ram/disk) | PASS | run1 |
| 18 independent of Claude | PASS (worker kept running after launcher exited; whole suite ran with no Claude process involvement in the worker) | run1 |

Defects found and fixed in this pass: harness blocked on inherited pipes of the detached worker; env overrides missing; recovery not logged. Fix commits on `claude/local-workforce-v2`.
Raw results: `run1.json/.log` (21/24 first run), `rerun-S2-S6-S7.json/.log` (7/7).
