# CS-0002 r001 (The Bellows, disposable practice) — diagnosis and recovery

**Owner's run (laptop, 2026-12-18 03:12 PT, worker + ComfyUI on hardware):** 2 candidates, both failed ("9/8 disconnected components", size).
**Cause (verified by splitting the raw GLBs into loose parts):** the whole concept sheet went to TRELLIS.2. It rebuilt every creature
drawing on the sheet (hero art, 4 orthographic views, 3 colour variations) as one scene: 8-9 bodies. The main body was only 60k of the
200k triangles. These were not overlapping LODs; refine.py hides LODs from previews. The "extra limbs" were extra creatures.
**Fixes:** `comfy/tools/prep_crops.py` isolates one clean crop per subject (`crops.png`: 8 crops, no text). `refine.py` classifies
pieces (main / attached anatomy kept / separate subject / debris). It can isolate the main subject (`isolate=main_subject`, never removes
attached teeth, claws or spines), aligns the yaw of image-made meshes, and fixes the ignored-rotation bug.
**Recovered originals (sandbox Blender 5.3.1 on the owner's raw GLBs; laptop run queued as task 8):** `repair_compare.png`.
Cand. 1 is 1 body, 30k tris, 0 non-manifold, 1.80×1.29×1.50 m (worst axis 24.9 %, organic provisional ≤ 25 %; the rearing hero pose
is shorter and taller than the 2.4×1.4×1.2 spec; not stretched). Cand. 2 is 1 body, worst axis 22.9 %. Both are unrigged. Lower
teeth are visible in the maw (ring of teeth). Which end is front is unverified, and the preview labels follow the fitted axes.
Originals untouched: production/output/CS-0002/rev-001/comfy-cand-*/ and production/awaiting_review/CS-0002_r001/.
