# Bugs

No runtime defects have been confirmed, because Unity has not been run.

**Potential risks to verify**, not reported as observed bugs:
- First import may reveal compile errors or missing package/core assemblies.
- Camera/body mesh may clip in some views; this is a graybox visual only.
- A locally velocity-driven grabbed rigidbody may oscillate or clip at high speed, particularly in prop stacks.
- URP package has been declared but its renderer pipeline asset is not configured.
- Scene generator creates a two-room local prototype; it is not a multiplayer demo.

When reproducing a real failure, add Unity version, steps, expected/actual, logs, severity and commit.


## Technical debt (known, accepted by the owner for now)
- **TD-001 Owner-driven movement is not validated by the host (D-009).** A modified client can move anywhere, pass closed doors and spoof the position the door range check uses. Not production-ready. Needs server-side movement bounds and reach checks before untrusted-peer play.
- **TD-002 NGO's built-in network simulator is a no-op (2.13.3).** Impairment uses the loopback proxy (D-010), which is simulated local evidence only.
