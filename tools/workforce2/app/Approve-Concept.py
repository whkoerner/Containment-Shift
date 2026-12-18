"""HUMAN-RUN tool: records the owner's production approval for one exact concept revision.
    python Approve-Concept.py Concepts/ENT-001/revision-001
The worker and Ollama never call this. The owner must type the concept ID to confirm."""
import sys, json, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import concepts

d = pathlib.Path(sys.argv[1])
c = concepts.load_concept(d)
print("Approve FOR MESH PRODUCTION: %s  revision %s  (%s)" % (c["name"], c["revision"], c["id"]))
print("Content hash:", c["_hash"])
if input("Type the concept ID to confirm: ").strip() != c["id"]:
    print("Not confirmed. Nothing written."); sys.exit(1)
concepts.write_approval(d, c["id"], via="Approve-Concept.py")
print("Approval recorded.")
