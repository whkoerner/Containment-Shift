# P01-M04 coolant recovery

The test scene is available in Unity under **Tools → Containment Shift → ProcGen → Open coolant recovery bench**. Enter Play. Watch the flow gauge and alarm. Try the bypass immediately, or wait for the process trip and then bypass and reset the cooled process. Restart and take the longer route: collect the kit, close the valve, patch the main line, reopen it, and reset if needed. Extract after stable cooling. The panel runs the host rules locally and stocks one kit at the fixture's tool rack. It is an isolated acceptance scene alongside Claude's physical interaction and multiplayer work.

| Contract | Behavior |
|---|---|
| Graph | Power runs from supply through breaker to pump. Coolant runs from reservoir through pump and valve, then through the selected branch to its return. Open routes determine flow. UI stations use stable bindings. |
| Simulation | 10 Hz integer integration. Gauge flow in mL/tick, inventory in mL and heat above ambient in J. Flow recirculates. Every leaked mL moves from tank to spill. The low-mounted pickup retains a reserve below the leaking line. The exchanger rejects bounded heat, and a protective trip removes the process heat load. Bypass and patch remain feasible after a late response. |
| Trusted host entry | Supply the connected actor ID and validate ownership, proximity and line of sight in the injected access predicate. Commands carry the observed revision and the stable target ID. Bound and rate-limit incoming intents on the host, call `Advance()` at 10 Hz and replicate its snapshot. Tick snapshots are immutable. The bench has a local actor only. |
| Generated mission | Run upstream layout validation before `CoolingMissionPlanner.TryBind`. Pump, valve, gauge and breaker bind to actual equipment cells. A tool rack can supply one patch kit. Blocked extraction and missing essential controls fail explicitly. If binding returns `MissingEquipment`, choose another supported mission or retry within the existing generation budget. Never publish this mission on that candidate. |
| Mission result | Stable cooling allows extraction at the designated room. Patching restores full flow and yields the optional repair outcome. Bypass saves time and preserves the kit while leaving the main line damaged. The versioned `CoolingOutcome` record can round-trip unresolved damage and spillage. The campaign layer still needs to store and apply it by run ID. |
| Manifest | Overlay version 1 projects host-owned static rules over a validated `FacilityLayout`. CSPG 1 and PR #13's ticket stay compatible. Coordinate identity fields, stable equipment port presentation, and snapshot/late-join transport with Claude before network adoption. |

## Verification commands

Plain .NET 8 with the existing test runner and NUnit 3.14:

```bash
dotnet run -c Release --project tools/procgen/tests/ProcGenTests.csproj -p:NUnitDll=/absolute/path/to/nunit.framework.dll
```

The Unity editor entry `ContainmentShift.ProcGen.EditorTools.CoolingBenchTools.BuildBench` creates the isolated Linux validation player. Start it with `-batchmode -nographics -csCoolingSmoke -logFile cooling-smoke.log`. Expect exit 0 and the `CS_COOLING_SMOKE PASS` line. This checks real player startup and the model executed by the panel. Manual controls, Windows, generated-facility traversal, NGO commands and late joins have separate acceptance criteria.

`fluid_variation`, `engineering_solutions` and `alternative_completion` are **Partial**. One working equipment chain and two feasible routes cover a limited part of each design direction. The other 101 settings are **Deferred**. Profile validation covers the exact default ratings for all 104.
