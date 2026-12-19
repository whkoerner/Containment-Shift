"""Provider states (stdlib only). A package install never makes a provider operational: each state needs the gates below it.

not_installed -> partially_installed -> installed -> environment_validated (G1) -> model_initialized (G2 + G3 on GPU)
-> inference_validated (G4, G5, G6a, G6b) -> integrated (selectable in the Studio pipeline) -> production_ready (G7 deformation, G8 repeatability)
failed: the latest validation stopped at a gate (state keeps the highest level reached plus the blocker). unsupported: hardware cannot run it."""
import json, pathlib

STATES = ["not_installed", "partially_installed", "installed", "environment_validated", "model_initialized", "inference_validated", "integrated", "production_ready"]
GATE_ORDER = ["1", "2", "3", "4", "6a", "5", "6b", "7", "8"]
GATE_NAMES = {"1": "Environment, dependencies, patch, checkpoints, proxy", "2": "Model init + checkpoint load (CPU), attention paths, Blender helper",
              "3": "GPU allocation, GPU attention, model on GPU", "4": "Inference: upstream example", "6a": "Validate example output",
              "5": "Inference: Marionette (optimized)", "6b": "Validate Marionette output", "7": "Deformation vs Studio rig", "8": "Multi-asset repeatability benchmark"}
UNSUPPORTED_CLASSES = {"unsupported_cuda_arch"}


def derive_state(install_ok, gates, integrated=False, sandbox=False):
    """gates: {gate_id: {"status": pass|fail|skipped, ...}}. sandbox=True runs cannot certify GPU gates (3+)."""
    if install_ok is None: return {"state": "not_installed", "level": "not_installed", "blocker": None}
    if not install_ok: return {"state": "partially_installed", "level": "partially_installed", "blocker": None}
    ok = lambda g: gates.get(g, {}).get("status") == "pass"
    level = "installed"
    if ok("1"): level = "environment_validated"
    if ok("1") and ok("2") and (ok("3") and not sandbox): level = "model_initialized"
    if level == "model_initialized" and all(ok(g) for g in ("4", "6a", "5", "6b")): level = "inference_validated"
    if level == "inference_validated" and integrated: level = "integrated"
    if level == "integrated" and ok("7") and ok("8"): level = "production_ready"
    fail = next(((g, gates[g]) for g in GATE_ORDER if gates.get(g, {}).get("status") == "fail"), None)
    if fail:
        cls = (fail[1].get("diagnosis") or {}).get("class")
        return {"state": "unsupported" if cls in UNSUPPORTED_CLASSES else "failed", "level": level, "blocker": {"gate": fail[0], "name": GATE_NAMES.get(fail[0]), "class": cls,
                "detail": (fail[1].get("diagnosis") or {}).get("detail"), "next_step": (fail[1].get("diagnosis") or {}).get("next_step")}}
    return {"state": level, "level": level, "blocker": None}


def load_state(wf, name):
    p = pathlib.Path(wf) / "providers" / "state" / name / "state.json"
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception: return None
