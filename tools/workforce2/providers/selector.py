"""Rigging-provider selection (pure, deterministic, explainable). The existing Studio rig ('studio') is ALWAYS the last candidate (fallback).
select(req, states, history, hw) -> ordered candidates with reasons; excluded providers are listed with why (nothing is silently skipped).
req: {"anatomy": "humanoid"|"quadruped"|"other", "needs": ["fingers","face","tail",...], "profile": "quick|balanced|high|maximum", "textured_original": bool}
states: {provider: {"state": ..., "level": ...}}  (providers/state/<name>/state.json)   history: {provider: {template: {"runs": n, "fail_rate": f}}}
hw: {"gpu_free_mb": int, "gpu_busy": bool}.  Provider capabilities come from provider.json["capabilities"]."""
USABLE = ("inference_validated", "integrated", "production_ready")
DEFAULT_CAPS = {"studio": {"anatomies": ["humanoid", "quadruped", "other"], "supports": ["fingers", "face", "tail", "extra_limbs"], "vram_mb": 0, "gpu": False}}


def select(req, states, history, hw, caps):
    caps = {**DEFAULT_CAPS, **caps}; out, excluded = [], []
    for name, c in caps.items():
        if name == "studio": continue
        st = (states.get(name) or {}).get("level", "not_installed")
        if st not in USABLE: excluded.append({"provider": name, "why": "state %s (needs inference_validated or better)" % st}); continue
        if req["anatomy"] not in c["anatomies"]: excluded.append({"provider": name, "why": "anatomy %s unsupported" % req["anatomy"]}); continue
        miss = [n for n in req.get("needs", []) if n not in c["supports"]]
        if miss: excluded.append({"provider": name, "why": "cannot provide %s (use studio modules or a hybrid)" % ", ".join(miss)}); continue
        if hw.get("gpu_busy") or hw.get("gpu_free_mb", 0) < c["vram_mb"] * 1.25: excluded.append({"provider": name, "why": "GPU unavailable now (free %s MB, needs %s MB)" % (hw.get("gpu_free_mb"), int(c["vram_mb"] * 1.25))}); continue
        h = (history.get(name) or {}).get(req["anatomy"]); score = 1.0
        if h and h["runs"] >= 2: score -= min(h["fail_rate"], 1.0) * 0.8
        else: score -= 0.1  # unproven for this anatomy
        out.append({"provider": name, "score": round(score, 2), "reason": "validated provider, %s" % ("history %d runs fail_rate %.2f" % (h["runs"], h["fail_rate"]) if h else "no history for this anatomy")})
    hs = history.get("studio", {}).get(req["anatomy"]); sscore = 0.5 if not hs or hs["runs"] < 2 else 1.0 - hs["fail_rate"] * 0.8
    if req.get("profile") == "quick": sscore += 0.3   # no GPU time
    out.append({"provider": "studio", "score": round(sscore, 2), "reason": "existing rig (fallback)" + ("; quick profile avoids GPU providers" if req.get("profile") == "quick" else "")})
    out.sort(key=lambda x: (-x["score"], x["provider"] == "studio")); studio = [x for x in out if x["provider"] == "studio"][0]
    out = [x for x in out if x["provider"] != "studio"] if False else out
    if out[-1]["provider"] != "studio": out.remove(studio); out.append(studio)   # fallback always last, even if it scores higher: it is tried only after providers that are eligible
    return {"order": [x["provider"] for x in out], "candidates": out, "excluded": excluded}
