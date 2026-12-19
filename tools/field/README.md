# Pump Annex 31

Use Unity 6000.6.7f1 at the repository root. Open **Tools → Containment Shift → Open first-person shift**, then Play. The builder preserves an existing FieldShift scene and does not modify Annex or build settings. For a clean regeneration use a fresh checkout. Build the Windows development player from the adjacent menu or use the installed Studio helper below.

On the laptop, **Play-Field.cmd** invokes the existing Studio Unity-Build.ps1 with a fresh project name, the remote field branch and FieldShiftBuild.Windows. It checks the reported commit and launches the experimental executable directly. The existing Play Latest Game helper searches these Builds folders but prioritizes stable builds. Leave that preference in place pending human acceptance. For a custom Studio path run Build-Field.ps1 with -Studio. No asset overlay, activation change or automatic promotion is needed.

## Controls

Start Solo / Host. Additional players use Join Local Host in separate processes on this computer. Use WASD, mouse, Shift and Space. Escape releases input. Resume recaptures it. Follow the turn indicator to the entrance in the lobby, aim at the teal door and press E. E picks up or drops orange salvage, F or left click throws. Release salvage before toggling a door.

In pump hall 4, aim at the orange manifold and press 1 to bypass. For a permanent fix, press K to toggle directions and get the yellow rack kit in room 7 with R. The kit belongs to the team. Aim at the manifold and press 2 to isolate, 3 to patch, 4 to reopen. Wait for each gauge update. R toggles the purple breaker in room 8. With power on, adequate flow, no leak and low heat, use R at the cyan gauge in room 4 to reset the trip. Reach the green column in room 9 and press R to extract the crew. Escape, disconnect and start a fresh session to replay.

## Test entry points

Linux batch build method FieldShiftBuild.Linux writes build/Field/Field.x86_64. Run bash tools/field/test.sh from project root. Each process has a 90 second limit. Inspect field-logs and require a zero exit and the appropriate host/peer marker. These scripted development checks exercise the production components but do not test human aiming or feel. The deployment is a fixed site with a shared manifest hash, not a general manifest transfer implementation. Host checks use replicated player transforms. Movement remains owner-driven and cannot resist a modified client.

The separate traversal command for the ProcGen demo player is -batchmode -nographics -pgWalkTest 1 -pgWalkStart 15 -pgWalkStyles Switchback -logFile ABSOLUTE_PATH. Research Wing seed 0xA96860D51B3AA8F3 goes from lobby 0 (-5,-4) to bay 19 (-23,-24). Lab 15 at (-23,5,-14) has a specimen tank, a partition at local z=4, and a 0.35 m scrap valve at local (4,3). Door 14 to 15 enters at (-20,5,-7). Door 15 to 16 exits at (-17,5,-12). The other outgoing doors lead to 20 and 24. The player is 1.8 m high, radius 0.30, step 0.30, skin 0.08 and slope limit 45 degrees. Portal clearance is 2 by 2.2 m, with 0.15 m inset walls and aligned 0.2 m floor slabs. The old solid loot marker was 0.375 m high at the top and occupied a free cell required for passage. Keep collision on physical grabbables, never on decorative loot.
