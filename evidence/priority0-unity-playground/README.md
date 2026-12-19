# Priority 0: Unity access, playable build, Asset Testing Playground (LOCAL laptop evidence, 2026-12-18)
- Unity 6000.6.7f1 (C:\Program Files\Unity\Hub\Editor) runs headless on the laptop through Studio launcher 35/36/39 (Unity-Build.ps1); the earlier "Unity blocked" note is obsolete.
- baseline-status.json: Windows development build of PR #6 `fix/annex-session-controls` @ 2dd4eac succeeded (exit 0). NOT play-tested by Claude. Door/grab/procgen not included.
- playground-status.json + autoshot.log + PNGs: playground player built by Unity, run unattended on the RTX 5070 Ti, spawned both staged assets, played the 8 Marionette clips (bounds moved, react clip visibly stretches the neck = the known rig defect), cycled LODs (25k/12k/5k/1.5k tris; Bellows 50k/25k/10k). avg frame 4.7-6.8 ms (MEASURED, dev build, 1280x720, 1-2 instances).
- user-supplied player.log + screenshot: the user's own run of the player (found a filename bug, fixed).
- workspace-verify.json: all nine desktop shortcuts exist and resolve.
Not validated: human first-person play, Unity import of materials beyond base/normal/AO, ORM maps, LODGroup/prefabs/colliders, performance with many instances, game features beyond the baseline branch.
