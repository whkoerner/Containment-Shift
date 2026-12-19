---
title: Third-party dependencies (Workforce 2.0 / Asset Studio)
project: Containment Shift
owner: Claude
updated: 2026-12-19
---

# Third-party dependencies

Binaries are never committed. Each dependency has a pinned source, a hash, an installer and a recorded fallback. The installer, not a person, reproduces the environment.

## fast-simplification 0.2.0 (quadric mesh decimation inside Blender)

| Field | Value |
|---|---|
| Purpose | LOD decimation in `blender/refine.py` `decimate()`. Replaced Blender COLLAPSE, which stalled at about 22.8k tris on CS-0010 and destroyed the cat. See [[Decisions]] D-Claude-2026-12-19. |
| Version | 0.2.0 (latest on PyPI as of 2026-12-19) |
| Source | https://pypi.org/project/fast-simplification/0.2.0/ ; upstream https://github.com/pyvista/fast-simplification |
| License | MIT (wheel METADATA `License-Expression: MIT` and LICENSE file). The wrapped C++ library sp4cerat/Fast-Quadric-Mesh-Simplification is MIT. The wheel also bundles `msvcp140.dll` (Microsoft VC++ runtime, redistributable, delvewheel-bundled). Commercial use is permitted. |
| Pin + integrity | `tools/workforce2/vendor.lock.json`: per-Python-tag win_amd64 wheels (cp311 to cp314) plus a Linux cp313 wheel, each with PyPI URL and sha256. The laptop wheel `fast_simplification-0.2.0-cp313-cp313-win_amd64.whl` has sha256 `fe735bd246d54cb7818695b0df68ce9abb1f7fabe8edd651559bda86466d8b3f`, identical to PyPI (verified 2026-12-19). |
| Compatibility | Must match Blender's bundled Python, not the system Python. Blender 5.3.1 uses Python 3.13, so `vendor/py313`. Needs numpy, which Blender bundles. If Blender moves to a Python without a pinned wheel, the installer stops with exit 4 and refine uses the fallback. |
| Required files | `vendor/py<XY>/fast_simplification/` (including `_simplify.pyd` and `_replay.pyd`), `fast_simplification.libs/msvcp140-*.dll`, `fast_simplification-0.2.0.dist-info/` |
| Install | `44 - Install Blender vendor packages.cmd` runs `Install-Vendor.ps1`. It detects Blender's Python from `config.json` `blender_exe`, downloads the pinned wheel (or reuses `vendor\wheels\`), verifies sha256 and extracts it. An existing install is renamed to `.bak-<ts>`, never deleted. The run ends with a real Blender check. It is idempotent: when the package is already verified it does nothing (`-Force` reinstalls). |
| Verification | `blender/vendor_check.py` decimates a 65,024-tri sphere to 5,000 through `refine.decimate()` and writes `reports/vendor-check.json`. The Studio healthcheck runs it too. LOCAL 2026-12-19 01:48: Blender 5.3.1 / Python 3.13.13, module loaded from `vendor\py313`, 5000/5000 tris in 0.14 s, ok. |
| Fallback | Blender COLLAPSE. `refine_report.json` records `decimator`. A LOD more than 10% over target raises a `decimation_stalled` defect, which blocks technical QA. `CS_DISABLE_VENDOR=1` forces the fallback for tests. LOCAL 2026-12-19 01:49: a forced-fallback Studio job used `blender_collapse`, stalled at 22,425 tris, and the Studio showed `decimation_stalled` as a blocker. |
| Rollback | Rename `vendor\py313.bak-<ts>` back. Without any vendor folder, refine still works on the fallback. |
