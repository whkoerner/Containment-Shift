# Asset Studio acceptance (REAL Windows laptop run)

Started 2026-12-18 04:20, 963 s. Workspace C:\Users\whkoe\Desktop\ContainmentShift-Workforce2\production-studio-acceptance (disposable).

| id | check | result | detail |
|---|---|---|---|
| A1 | import one concept image | PASS | CS-0001; original stored byte-identical |
| A2 | multiple reference views of one asset grouped into one concept | PASS | {'groups': [{'files': ['pump_front.png', 'pump_side.png', 'pump_three-quarter.png'], 'why': 'same base name'}], 'note': ''} |
| A3 | batch of independent concepts -> separate jobs (generic ChatGPT names kept apart) | PASS | {'auto': [['ChatGPT Image Dec 18_ 2026_ 01_00_00 AM.png'], ['ChatGPT Image Dec 18_ 2026_ 01_01_00 AM.png'], ['ChatGPT Image Dec 18_ 2026_ 01_02_00 AM.png']], 'note': "3 image(s) have generic names (e.g. ChatGPT downloads); kept separate. Use 'Ask Ollama' or regroup by hand if they show the same asse |
| A3b | Ollama grouping suggestion (pump views together, wall apart) | PASS | {'groups': [['a.png', 'c.png'], ['b.png']], 's': 11.5, 'err': None} |
| A4 | extract description from a concept image with the local vision model | PASS | {'seconds': 20.8, 'name': 'THE BELLOWS', 'category': 'Creature (Hostile)', 'text_chars': 3501, 'dims': {'x': 2.4, 'y': 1.4, 'z': 1.2}, 'conflicts': [], 'error': None} |
| A5 | edit incorrect extracted information (saved, original artwork unchanged) | PASS | {'before_category': None, 'after': 'creature'} |
| A6 | owner approval (hash-bound; wrong typed ID refused) [TEST FIXTURE approval typed by the harness] | PASS | approved for production by owner (hash verified) |
| A8 | Start runs the real worker (Start-Workforce.ps1) | PASS | Worker started, PID 41768. Log: C:\Users\whkoe\Desktop\ContainmentShift-Workforce2\production-studio-acceptance\prod\logs\worker.log  |
| A9 | pause and resume control the real worker | PASS | {'state_while_paused': 'paused'} |
| A16 | closing the app does not stop the worker; reopening recovers real status | PASS | {'worker_pid': 41768, 'after_reopen': 'running', 'stage': 'selecting modeling method'} |
| A13 | Live Preview data during production (stage, renders, Ollama instructions) | PASS | {'stages': ['Blender refinement', 'ComfyUI: CLIPVisionLoader', 'ComfyUI: DecimateMesh', 'ComfyUI: KSampler', 'ComfyUI: MeshToFile3D', 'ComfyUI: PaintMesh', 'ComfyUI: RemeshMesh', 'ComfyUI: RemoveBackground', 'ComfyUI: RescaleCFG', 'ComfyUI: SaveGLB', 'ComfyUI: VaeDecodeShapeTrellis', 'ComfyUI: VaeDe |
| A14 | background production of the approved concept | PASS | {'id': 2, 'rev_dir': 'C:\\Users\\whkoe\\Desktop\\ContainmentShift-Workforce2\\production-studio-acceptance\\prod\\Concepts\\CS-0002\\revision-001', 'concept_id': 'CS-0002', 'revision': 1, 'content_hash': '6cf4a74381252e2a638bd6ca27aa91ebe77c96eea561add739a1d151a2072053', 'priority': 5, 'state': 'awa |
| A7 | unapproved concept refused; practice concept runs without approval | PASS | {'unapproved': 'rejected: no approval.json (preliminary creative feedback is not production approval)', 'practice_state': 'awaiting_review', 'practice_error': None} |
| A17 | view completed assets (candidates with front/side/rear/three-quarter renders, dims, tris, validation) | PASS | [{'name': 'candidate_1', 'valid': True, 'dims_m': [1.197, 1.6, 1.1953], 'tris': 1252, 'seconds': 18.2}, {'name': 'candidate_2', 'valid': True, 'dims_m': [1.197, 1.6, 1.1953], 'tris': 1252, 'seconds': 17.3}] |
| A19 | periodic supervisor review packages written (interval shortened to 1 min for the test) | PASS | {'packages': ['20261218-0428', '20261218-0422'], 'cli': None} |
| A20 | production completes with no Claude involvement | PASS | Claude CLI on this PC: None |
| A18 | submit corrections: permitted change produced; creative change refused (needs new revision); regeneration produced | PASS | {'worn': ['awaiting_review', ''], 'second_motor': ['blocked', "needs a new approved concept revision: The owner's feedback requests adding a 'second motor stacked on top' and a 'ladder'. These are new components that alter the object's geometry beyond the defined"], 'regen': ['awaiting_review', '']} |
| A12 | Live Blender: a VISIBLE Blender window runs the trusted generator step by step | PASS | {'gui_process': '"C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --factory-startup --python C:\\Users\\whkoe\\Desktop\\ContainmentShift-Workforce2\\blender\\gen.py -- C:\\Users\\whkoe\\Desktop\\ContainmentShift-Workforce2\\production-studio-acceptance\\prod\\output\\CS-0006\\rev-00 |
| A11 | emergency stop kills the worker and its own Blender job only | PASS | {'worker': 36604, 'blender_child': 20880, 'other_blender_before': [], 'other_blender_after': [], 'user_ollama_unchanged': True} |
| A15 | persistent queue recovery after emergency stop | PASS | {'state': 'awaiting_review'} |
| A10 | safe stop: worker exits at the next safe step; task state preserved (pending or finished, never stuck 'running') | PASS | {'task_state': 'pending'} |
| A21a | thermal and storage limits pause the worker (controlled TEST sensor values; GPU never heated) | PASS | {'thermal': True, 'storage': True} |
| A21b | maximum runtime enforced (0.05 h) | PASS | stopped |

PASS 23 / 23