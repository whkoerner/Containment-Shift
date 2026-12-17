# Verification by project layout

For the root-layout Annex use ProjectSettings/ProjectVersion.txt, the saved Assets/ContainmentShift/Scenes/Annex_Greybox.unity, its referenced prefab and active build profile. Verify those paths on the candidate. Reuse the [hosted harness](https://github.com/whkoerner/Containment-Shift/tree/c77fe225df15b80339b4f3d7f2204a4655688ee9/tools/qa) and its [workflow](https://github.com/whkoerner/Containment-Shift/blob/c77fe225df15b80339b4f3d7f2204a4655688ee9/.github/workflows/annex-cloud-playtest.yml). The push trigger is scoped to its QA branch. Review trigger and secret availability before porting. Keep secret-backed builds on trusted code.

Use the Linux standalone checks in TEST_RESULTS.md for compatible revisions. For Windows, build with matching standalone support, launch host and client in separate processes and retain separate logs. Record spawn, input focus, Escape → W stationary → Resume → W moves, collision, mutual visibility, disconnect and fresh session. Save console errors, OS, UTC, SHA and reproduction. Repeat at four processes for Gate A. Use independent human observation for readability, comfort and fun.

## Historical nested-project test procedure


1. Install **Unity Hub**, Unity **6000.3.25f1** with **Windows Build Support (IL2CPP)** on a compatible PC.
2. Clone branch feat/phase1a-graybox-foundation and open its **UnityProject** subdirectory in Unity Hub.
3. Check Console and Package Manager. Confirm Input System 1.20.1, URP 17.3.0 and Test Framework 1.6.0 resolve; inspect actual Packages/packages-lock.json before committing.
4. If prompted to enable the new Input System and restart the Editor, accept it; verify **Edit > Project Settings > Player > Other Settings > Active Input Handling** is set to **Input System Package (New)** or Both. Otherwise Keyboard.current can remain null.
5. In Unity choose **Containment Shift > Generate Phase 1 Graybox Scene**. The command must create Assets/ContainmentShift/Scenes/Phase1Graybox.unity and register it in the build scenes. If the menu/compiler fails, log the error; do not mark pass.
6. Press Play. Mouse click to lock; WASD, Space, Escape; look at a prop, press E, Q to drop, F to throw. Walk into walls and the door. E on door swings door. E on switch toggles red light. Confirm 12 rigidbody props.
7. Open **Window > General > Test Runner**, EditMode and run InteractionRulesTests. Capture four real pass/fail results and Unity version.
8. Restart Editor and verify scene persists without lost scripts/materials/colliders or missing references; generator must refuse overwrite.
9. Use Build Profiles to produce a Windows standalone. Run exe and repeat mouse/keyboard, collision, grab, switch and door checks.
10. Before merging, commit the editor-generated .unity file, its .meta, build-scene metadata and any required project settings and package lock from a clean import. Confirm no Library, Temp, binaries or credentials are staged.
11. Multiplayer validation is separate: host+1 and host+3 real standalone processes, ownership conflict, reconnect, packet impairment, synchronization and Steam route must each be recorded when implemented. A solo playtest does not prove any of them.

Capture timestamp UTC, exact commit, editor, OS/hardware, console errors, outcome and logs in TEST_RESULTS.md. Never use an unconditional green assertion.
