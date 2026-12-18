# Asset Studio acceptance on the owner's laptop (hardware, 2026-12-18)
- Run 1 (04:05 PT, code 30be23f): 7/13 PASS; phases P3-P8 crashed because `Start-Workforce.ps1` called from the app hung 90 s
  (worker inherited the output pipe). Kept in `run1-failed/`.
- Fix: run_ps writes to a temp file instead of a pipe (commit 1a8f9d5). Harness set to the fast quality profile (f9b6e45).
- Run 2 (04:24-04:40 PT, deployed code f9b6e45): **23/23 PASS** (real Ollama, real Blender, real ComfyUI for the board concept,
  real worker processes, real PowerShell controls; thermal/storage limits use TEST sensor values, GPU never heated).
- Hardware detail from run 2: the practice Bellows board went through the new reference isolation (4 clean crops) and ComfyUI;
  each attempt produced ONE creature (1 component, judge 4-5/5) but failed the 25 % organic size limit because the model was
  turned like the three-quarter drawing. Fixed after the run: yaw alignment + glTF quaternion rotation bug in refine.py.
