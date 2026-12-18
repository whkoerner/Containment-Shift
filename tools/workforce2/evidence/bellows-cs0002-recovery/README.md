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

## Hardware runs on the laptop (2026-12-18, deployed code 137cb61 / repair at e11612d)
- Task 8 (10:04): repair of the original candidate 1 in the laptop's Blender, 15 s. Result is identical to the sandbox run (1 body, 30k tris, 0 non-manifold, 1.80×1.29×1.50 m).
- Task 7, first try (10:04): ran 2 attempts, then the laptop slept at 10:09. Worker and ComfyUI died. A restart at 10:25 recovered the task
  (unexpected termination + queue recovery on real hardware). Fix: the worker keeps the PC awake while running; generations time out at 10 min.
- Task 7 Quality run (10:27-10:37): 4 generation attempts across 3 reference crops, 60-98 s each, peak device VRAM 11.2-11.7 GB.
  Each attempt gave 1 body with 0 separate subjects. 3 were validated; 1 failed on a single non-manifold edge. The run stopped early because the
  Ollama judge gave 5/5. Kept: candidate_1 = attempt 3 (crop_02, 15 % size, judge 5) and candidate_2 = attempt 1 (hero crop, 23 %).
  `cs0002_quality_run.png`. The earlier review folder (original candidates + repair) was moved to awaiting_review/_history, not deleted.
- Observations: candidate_1's reference crop is one of the colour VARIATIONS on the sheet (blue-grey), so its texture follows that
  variation. LOD0 is 50k tris (config default) against the sheet's 15-30k budget, because the concept has no max_triangles field.
  The judge score is a preliminary local-model opinion. Unrigged.
