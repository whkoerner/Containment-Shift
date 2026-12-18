"""Optimization profile resolver. python opt_profiles.py <asset_id> <category> [profile] -> JSON budget. Pure data lookup; no model involvement."""
import json, pathlib, sys
P = json.load(open(pathlib.Path(__file__).parent / "profiles" / "optimization_profiles.json"))

def resolve(asset_id, category, profile="automatic", instances=1):
    c = dict(P["categories"][category]); ov = P["overrides"].get(asset_id)
    if ov: c.update({k: v for k, v in ov.items() if k not in ("reason", "category")}); c["override_reason"] = ov["reason"]
    if profile == "automatic":
        profile = "background_asset" if (instances >= 16 and not c.get("skinned")) else ("performance_focused" if instances >= 8 else "balanced")
    pr = P["profiles"][profile]; s = pr.get("lod_scale", 1.0)
    c["lod_tris"] = [None if t is None else int(t * s) for t in c["lod_tris"]]
    c["profile"] = profile; c["category"] = category; c["graphics_presets"] = P["graphics_presets_metadata"]
    return c

if __name__ == "__main__":
    print(json.dumps(resolve(sys.argv[1], sys.argv[2], *(sys.argv[3:4] or ["balanced"])), indent=1))
