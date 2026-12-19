"""Concept import utility: python import_concept.py <ConceptsRoot> <ID> --name N --category C [--desc file.md] [--images a.png b.png] [--dims X Y Z] [--disposable]
Creates the next revision folder (never edits an existing revision; a new revision invalidates earlier approval). Never writes approval.json."""
import sys, json, shutil, pathlib, argparse
ap = argparse.ArgumentParser(); ap.add_argument("root"); ap.add_argument("id"); ap.add_argument("--name", required=True); ap.add_argument("--category", required=True)
ap.add_argument("--desc"); ap.add_argument("--images", nargs="*", default=[]); ap.add_argument("--dims", nargs=3, type=float); ap.add_argument("--disposable", action="store_true")
ap.add_argument("--extra", help="JSON file with extra concept fields (materials_colors, prohibited_changes, backstory, ...)")
a = ap.parse_args()
cd = pathlib.Path(a.root) / a.id; cd.mkdir(parents=True, exist_ok=True)
rev = len([p for p in cd.iterdir() if p.name.startswith("revision-")]) + 1
d = cd / ("revision-%03d" % rev); d.mkdir()
c = {"id": a.id, "revision": rev, "name": a.name, "category": a.category, "status": "Draft"}
if a.dims: c["dimensions_m"] = dict(zip("xyz", a.dims))
if a.disposable: c["disposable_test"] = True
if a.extra: c.update(json.load(open(a.extra)))
c["reference_images"] = []
for im in a.images: shutil.copy(im, d / pathlib.Path(im).name); c["reference_images"].append(pathlib.Path(im).name)
if a.desc: shutil.copy(a.desc, d / "description.md")
json.dump(c, open(d / "concept.json", "w"), indent=1)
print("Imported", d, "- NOT approved. Preliminary creative approval != production approval; run Approve-Concept.py to authorize.")
