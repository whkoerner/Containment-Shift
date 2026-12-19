"""Facial-module isolation matrix (SANDBOX/Blender; needs bpy). Runs rig.py once per configuration on the same mesh and records which module regresses
the body/jaw tests. Usage: python tests/face_isolation.py mesh.glb forward_x forward_y forward_z out_dir [name ...]"""
import json, subprocess, sys, pathlib, os
HERE = pathlib.Path(__file__).resolve().parents[1]
CONFIGS = {"base": None, "eyes": {"eyes": True}, "eyelids": {"eyelids": True}, "tongue": {"tongue": True}, "jaw": {"expandable_jaw": True, "jaw_segments": 3}, "throat": {"throat": True},
           "full": {"eyes": True, "eyelids": True, "tongue": True, "expandable_jaw": True, "jaw_segments": 3, "throat": True}}
def run(mesh, fwd, out, names):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); res = {}
    for n in names:
        req = {"source": mesh, "out_name": n, "template": "humanoid", "forward": fwd, "clips": [], "preview": False}
        if CONFIGS[n]: req["face"] = CONFIGS[n]
        rj = out / (n + "_req.json"); rj.write_text(json.dumps(req)); od = out / n
        subprocess.run(["bash", os.environ.get("BL_SH", "/tmp/bl.sh"), str(HERE / "blender" / "rig.py"), str(rj), str(od)], capture_output=True)
        rep = json.loads((od / "rig_report.json").read_text()); d = {t["pose"]: t for t in rep["deformation"]}
        res[n] = {"bones": rep["skeleton"]["bones"], "failed": rep["deformation_summary"]["failed"], "face": (rep.get("face_bones") or {}).get("added"),
                  "jaw_open_25": {k: d["jaw_open_25"][k] for k in ("pass", "edge_stretch_p999", "new_self_intersections")}}
    (out / "isolation.json").write_text(json.dumps(res, indent=1)); return res
if __name__ == "__main__":
    a = sys.argv[1:]; names = a[5:] or list(CONFIGS)
    print(json.dumps(run(a[0], [float(a[1]), float(a[2]), float(a[3])], a[4], names), indent=1))
