# Test A run 3 - fresh Marionette through installed Studio (LOCAL, laptop, unattended)
Job job-20261218-140614, installed commit d3d6891, submitted via Studio API (launcher 34). No human click, no human visual review.
Stages: brief, concept (judge accepted first try), TRELLIS 102 s, refine 62 s (LOD 25k/12k/5k/1.5k, 0 non-manifold), rig 25 s (1 try), gate.
Verdict: NOT gameplay-ready. Deformation 9/20 pass, clips 2/8 pass (idle, turn).
Rig diagnostics: bones with no vertices = neck, upperarm.L/R, forearm.L/R, thumb/index R -> arm bones are misplaced for this body (arms close to torso / fused), hand bones own the shoulder-area vertices; hip stretch owned by chest; neck stretch owned by jaw. Foot lock works (walk/run slide 0.11/0.09 cm, 0 penetration locally).
Concept caveat: chosen figure has visible eyes/mouth though brief says featureless; vision judge is not reliable on that point.
Unity not tested.
