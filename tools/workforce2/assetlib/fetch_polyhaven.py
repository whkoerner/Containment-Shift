"""Curated, license-verified free asset acquisition (Poly Haven, CC0). Stdlib only. Runs on the laptop.
Originals are written once to library/originals/polyhaven/<id>/ and never modified; registry rows are added to library/registry.json.
License is read from Poly Haven's own published terms (all assets CC0) and recorded with the source URL + retrieval date; nothing is invented.
Usage: python fetch_polyhaven.py [--lib DIR]"""
import json, hashlib, urllib.request, pathlib, sys, time, datetime, argparse

API = "https://api.polyhaven.com"
UA = {"User-Agent": "ContainmentShift-Workforce2/1.0 (game asset library; contact: project owner)"}
MODELS = ["Barrel_01", "barrel_03", "bench_vice_01", "drill_press_01", "exterior_aircon_unit", "caged_hanging_light", "fire_alarm", "hand_truck", "utility_box_01", "flood_lights"]
# 2026-12-18 selective expansion (owner STEP 10): industrial machinery, modular pipes/ducts, storage, tools, protective equipment, loot. All CC0 per Poly Haven.
MODELS += ["portable_generator", "old_military_compressor", "propane_tank", "small_lpg_tank", "modular_industrial_pipes_01", "modular_pipes",
           "modular_airduct_rectangular_01", "modular_airduct_circular_01", "modular_electric_cables", "power_box_01", "steel_frame_shelves_01",
           "worn_metal_rack", "tool_cart", "industrial_storage_cart", "metal_tool_chest", "metal_toolbox", "old_gas_mask", "korean_fire_extinguisher_01",
           "mounted_fluorescent_lights", "security_camera_01", "plastic_crate_03", "old_military_crate", "metal_jerrycan", "pipe_wrench",
           "retro_multimeter", "medical_box", "long_life_food", "ammo_box", "rollershutter_door", "vintage_spacecraft_instrument"]
TEXTURES = ["rusty_metal_02", "metal_plate", "concrete_floor_worn_001", "corrugated_iron", "rusty_metal_03", "painted_concrete"]  # missing ids are reported and skipped, never guessed
LICENSE = {"spdx": "CC0-1.0", "name": "Creative Commons Zero 1.0", "url": "https://polyhaven.com/license",
           "commercial": True, "modification": True, "redistribution": True, "attribution_required": False, "ai_processing": True,
           "note": "Poly Haven states all assets are CC0 and may be used for any purpose, including training AI models (docs.polyhaven.com/en/faq). Attribution not required but credit appreciated."}

def get(url, binary=False):
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
    return r if binary else json.loads(r)

def sha(b): return hashlib.sha256(b).hexdigest()

def fetch_model(aid, lib, log):
    info = get(f"{API}/info/{aid}"); files = get(f"{API}/files/{aid}")
    g = files["gltf"]["1k"]["gltf"]
    d = lib / "originals" / "polyhaven" / aid; d.mkdir(parents=True, exist_ok=True)
    hashes = {}
    main = get(g["url"], True); (d / pathlib.Path(g["url"]).name).write_bytes(main); hashes[pathlib.Path(g["url"]).name] = sha(main)
    for rel, inc in g.get("include", {}).items():
        b = get(inc["url"], True); p = d / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b); hashes[rel] = sha(b)
    prev = lib / "previews" / f"polyhaven_{aid}.png"; prev.parent.mkdir(parents=True, exist_ok=True)
    try: prev.write_bytes(get(f"https://cdn.polyhaven.com/asset_img/thumbs/{aid}.png?height=256", True))
    except Exception as e: log(f"  no preview for {aid}: {e}")
    return {"id": f"polyhaven-{aid}", "name": info.get("name", aid), "creator": ", ".join(info.get("authors", {}).keys()) or "Poly Haven",
            "source": "polyhaven", "kind": "model", "url": f"https://polyhaven.com/a/{aid}", "retrieved": datetime.date.today().isoformat(),
            "license": LICENSE, "categories": info.get("categories", []), "tags": info.get("tags", []),
            "files": hashes, "original_dir": str(d.relative_to(lib)), "formats": ["gltf"], "preview": str(prev.relative_to(lib)) if prev.exists() else None,
            "dimensions_m": None, "poly_count": None, "materials": None, "rigged": "rigged" in info.get("categories", []),
            "limitations": "Realistic PBR scan-style asset; style may differ from stylized kits. Not yet inspected in Blender (inspection fills dimensions/poly_count/materials)."}

def fetch_texture(aid, lib, log):
    info = get(f"{API}/info/{aid}"); files = get(f"{API}/files/{aid}")
    d = lib / "originals" / "polyhaven" / aid; d.mkdir(parents=True, exist_ok=True); hashes = {}
    for mp in ("Diffuse", "nor_gl", "Rough"):
        try: u = files[mp]["1k"]["jpg"]["url"]
        except Exception: continue
        b = get(u, True); n = pathlib.Path(u).name; (d / n).write_bytes(b); hashes[n] = sha(b)
    return {"id": f"polyhaven-{aid}", "name": info.get("name", aid), "creator": ", ".join(info.get("authors", {}).keys()) or "Poly Haven", "source": "polyhaven", "kind": "material",
            "url": f"https://polyhaven.com/a/{aid}", "retrieved": datetime.date.today().isoformat(), "license": LICENSE, "categories": info.get("categories", []), "tags": info.get("tags", []),
            "files": hashes, "original_dir": str(d.relative_to(lib)), "formats": ["jpg 1k PBR (diffuse, normal GL, roughness)"], "preview": None,
            "limitations": "1k maps only (sufficient for prototyping)."}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--lib", default=str(pathlib.Path(__file__).parent)); a = ap.parse_args()
    lib = pathlib.Path(a.lib); lib.mkdir(parents=True, exist_ok=True)
    regp = lib / "registry.json"; reg = json.loads(regp.read_text()) if regp.exists() else {"assets": {}}
    lf = open(lib / "fetch.log", "a")
    def log(m): print(m); lf.write(m + "\n"); lf.flush()
    for kind, ids, fn in (("model", MODELS, fetch_model), ("texture", TEXTURES, fetch_texture)):
        for aid in ids:
            key = f"polyhaven-{aid}"
            if key in reg["assets"]: log(f"skip {key} (already in registry)"); continue
            try: reg["assets"][key] = fn(aid, lib, log); log(f"OK {kind} {aid}")
            except Exception as e: log(f"SKIP {kind} {aid}: {e}")
            regp.write_text(json.dumps(reg, indent=1)); time.sleep(0.5)
    log(f"registry: {len(reg['assets'])} assets")
if __name__ == "__main__": main()
