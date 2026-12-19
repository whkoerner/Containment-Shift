"""Studio -> Unity bridge. Stages generated assets into the isolated Unity playground project as plain files + import.json (structured import manifest);
the Unity editor script (unity_playground/.../PlaygroundBuilder.cs) imports them, builds the playground scene and a Windows player.
CLI: unity_bridge.py add --kind job|candidate --path DIR --id ID [--status S] | list | stage-all --project P
Nothing here modifies the game's production content; assets only ever land in the playground project's Playground/Assets folder."""
import argparse, json, pathlib, shutil, sys, time

WF = pathlib.Path(__file__).resolve().parent.parent
LIST = WF / "production" / "playground_assets.json"


def _load():
    return json.loads(LIST.read_text(encoding="utf-8")) if LIST.exists() else []


def add(kind, path, aid, status="experimental", name=None):
    L = [x for x in _load() if x["id"] != aid]; L.append({"id": aid, "kind": kind, "path": str(path), "status": status, "name": name or aid, "added": time.strftime("%Y-%m-%dT%H:%M:%S")})
    LIST.parent.mkdir(parents=True, exist_ok=True); LIST.write_text(json.dumps(L, indent=1), encoding="utf-8"); return L


def lod_maps(folder, prefix, n_lods, legacy_base=None):
    """Per-LOD texture set. v2 refine unwraps EVERY LOD separately, so LODn must use LODn's own maps (never LOD0's).
    Returns ([{basecolor, normal, ao, metallic_smoothness}], [files], [warnings]). metallic_smoothness is packed from the baked ORM
    (Unity Standard/URP Lit: R=metallic, A=smoothness = 1 - roughness)."""
    folder = pathlib.Path(folder); maps, files, warns = [], [], []
    for i in range(n_lods):
        m = {}
        for k in ("basecolor", "normal", "ao"):
            f = folder / ("%s_LOD%d_%s.png" % (prefix, i, k))
            if not f.exists() and i == 0 and legacy_base and k == "basecolor" and (folder / (legacy_base + "_basecolor.png")).exists(): f = folder / (legacy_base + "_basecolor.png")
            if f.exists(): m[k] = f.name; files.append(f)
        orm = folder / ("%s_LOD%d_orm.png" % (prefix, i)); msf = folder / ("%s_LOD%d_metallic_smoothness.png" % (prefix, i))
        if msf.exists(): m["metallic_smoothness"] = msf.name; files.append(msf)   # written by refine.py (no PIL needed)
        elif orm.exists():
            try:
                from PIL import Image
                r, g, b = Image.open(orm).convert("RGB").split()
                ms = Image.merge("RGBA", (b, b, b, g.point(lambda v: 255 - v)))
                out = folder / ("%s_LOD%d_metallic_smoothness.png" % (prefix, i))
                if not out.exists() or out.stat().st_mtime < orm.stat().st_mtime: ms.save(out)
                m["metallic_smoothness"] = out.name; files.append(out)
            except Exception as ex: warns.append("LOD%d metallic/smoothness not packed: %r" % (i, ex))
        if "basecolor" not in m: warns.append("LOD%d has no own base colour (it will render untextured, never with another LOD's UVs)" % i)
        maps.append(m)
    return maps, files, warns


def _collect(e):
    """Return (spec dict, [files to copy]) for one playground list entry."""
    p = pathlib.Path(e["path"]); files = []; spec = {"id": e["id"], "name": e["name"], "status": e["status"], "warnings": "", "source": str(p), "height_m": 0.0, "models": [], "lod_maps": []}; lodw = []
    if e["kind"] == "job":
        job = json.loads((p / "job.json").read_text(encoding="utf-8")); r = p / "refine" / "r"; cd = r / "character"
        best = (job.get("stages") and [s for s in job["stages"] if s["name"] == "rig"][0].get("outputs") or {}).get("best_try", 0)
        tries = sorted(cd.glob("try%s_*" % best)) or sorted(cd.glob("try*"))
        td = tries[0]; models = sorted(td.glob("asset_rigged_LOD[0-9]_rigged.fbx"))
        files += models; spec["models"] = [m.name for m in models]
        maps, mf, mw = lod_maps(r, "asset", len(models)); files += mf; spec["lod_maps"] = maps; lodw = mw
        try:
            rep = json.loads((td / "rig_report.json").read_text(encoding="utf-8")); spec["height_m"] = rep["mesh"]["dims_m"][2]
        except Exception: pass
        v = job.get("verdict") or {}
        spec["warnings"] = "; ".join(lodw + (v.get("blockers", []) if not v.get("gameplay_ready") else []))[:600]
    else:  # candidate folder from the review queue (static mesh + LODs)
        base = sorted(p.glob("*.glb"))[0].stem if not list(p.glob("*_LOD1.fbx")) else sorted(p.glob("*_LOD1.fbx"))[0].stem.replace("_LOD1", "")
        models = [p / (base + ".fbx")] + [p / ("%s_LOD%d.fbx" % (base, i)) for i in (1, 2, 3)]
        models = [m for m in models if m.exists()]; files += models; spec["models"] = [m.name for m in models]
        maps, mf, lodw = lod_maps(p, base, len(models), legacy_base=base); files += mf; spec["lod_maps"] = maps
        rr = p / "refine_report.json"
        try: spec["height_m"] = json.loads(rr.read_text(encoding="utf-8"))["lod0"]["dims_m"][2]
        except Exception: spec["height_m"] = 2.0
        spec["warnings"] = "; ".join(["static mesh: not rigged, no animations"] + lodw)
    return spec, files


def stage_all(project):
    dest_root = pathlib.Path(project) / "Assets" / "ContainmentShift" / "Playground" / "Assets"; out = []
    if dest_root.exists():
        for d in dest_root.iterdir():
            if d.is_dir(): shutil.rmtree(d, ignore_errors=True)
    for e in _load():
        try:
            spec, files = _collect(e); d = dest_root / e["id"]; d.mkdir(parents=True, exist_ok=True)
            for f in files: shutil.copy2(f, d / pathlib.Path(f).name)
            (d / "import.json").write_text(json.dumps(spec, indent=1), encoding="utf-8"); out.append({"id": e["id"], "models": len(spec["models"]), "warnings": spec["warnings"]})
        except Exception as ex: out.append({"id": e["id"], "error": repr(ex)})
    print(json.dumps(out, indent=1)); return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--kind"); ap.add_argument("--path"); ap.add_argument("--id"); ap.add_argument("--name")
    ap.add_argument("--status", default="experimental"); ap.add_argument("--project"); a = ap.parse_args()
    if a.cmd == "add": print(json.dumps(add(a.kind, a.path, a.id, a.status, a.name), indent=1))
    elif a.cmd == "list": print(json.dumps(_load(), indent=1))
    elif a.cmd == "stage-all": sys.exit(0 if all("error" not in x for x in stage_all(a.project)) else 1)
