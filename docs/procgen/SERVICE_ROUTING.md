# Facility service routing and offline QA

**P01-M04-T03 follow-on · Sol.** Base `e003c8c5d4eb7be47e0c3334a97c10837464d597` (`sol/generated-dynamic-sockets`). The existing coolant overlay says which equipment is connected. Service routing v1 adds a deterministic room-crossing plan for each of those typed links. It is an opt-in projection of an existing validated CSPG 1 facility and its bound coolant graph. Same-room links record their stable endpoint IDs and an empty crossing list. The sweep uses the shipped owner profile and existing mission proof.

## Routing contract

- The primary path minimizes room crossings. It uses doors and stairs, with ties settled by ordered destination ID and opening geometry. Windows never carry a planned path. Routes use the terrain and equipment that the existing generator produced.
- For a cross-room electrical link, the alternate search excludes every room pair used by the selected primary, even if there are several openings between that pair of rooms. An empty alternate means this search found no independent path around the selected primary. A different pair of routes may exist if the primary itself were allowed to change.
- Each hop carries its directional room IDs, crossing kind and door opening coordinates. The crossings are planning candidates for a chase or a riser. Room centres in the SVG only illustrate adjacency. The plan supplies neither an overhead mesh path nor a guarantee that a pipe, cable tray or CharacterController will fit.
- A missing room or disconnected equipment path rejects the entire projection. This leaves the existing coolant simulation, mission selection and player interaction behavior intact. Both electrical paths can share their origin, destination, and intermediate rooms. The alternate is an option for future authoring, with no simulated switching or backup power.
- Keep CSPG, generator, seed labels and network protocol revisions separate from service-routing revisions. The report records the catalog hash, profile and calibration identities, coolant overlay version, service schema version and exact facility seeds. Keep the commit checked out with each evidence bundle.

## Running the QA sweep

Run from the Unity project root with .NET 8. The optional fifth argument enables service routing and the JSON report. The existing positional Markdown and hash outputs still work. Use an existing output directory.

```bash
dotnet run --project tools/procgen -c Release -- 100 1 /tmp/procgen.md /tmp/procgen.hash /tmp/procgen.json
dotnet run --project tools/procgen -c Release -- --case research_wing 0xA96860D51B3AA8F3 /tmp/procgen-replay.json
dotnet run --project tools/procgen/tests -c Release -p:NUnitDll=/absolute/path/to/nunit.framework.dll
```

Use 100, 1,000 or 10,000 seeds **per archetype** for development, regression or extended checks. The JSON schema includes exact unexpected failure cases, expected equipment skips by cause, mission solution counts, service path coverage, layout diversity and representative seeds. Optional SVGs illustrate the first cross-room route found for an archetype, preferring the first with an alternate. Use fresh output paths per run. Artifacts and exit status belong to the same run. Exit 0 means the enabled checks passed. Missing optional mission equipment is reported as a skip. Exit 1 means a check failed and exit 2 means an invalid invocation or catalog.

For Studio, let the existing application invoke an approved deterministic command on a trusted checkout and retain its JSON, Markdown, exit status and source revision together. The exact-case mode takes the archetype and facility seed from the report. The model can classify the result or propose a new case, and the deterministic tools produce and verify the evidence. The command does not add a second Studio scheduler.

## Asset handoff for Claude

Use the existing [facility asset interface](https://github.com/whkoerner/Containment-Shift/blob/f2ff7c89be8c01e95a7d5450cb67dd638303f61c/docs/architecture/PROCGEN_ASSET_INTERFACE.md) for metre-grid room footprints, Y-up and +Z-forward import, Y=0 walking surface, slab, door frame and stair clearance. Publish the intended navigable box, structural shell bounds, colliders and decorative mesh bounds separately. Derive interior clearance from the manifest and generated room, including its ceiling height and the slab above. Keep equipment colliders within assigned footprints and reserve the declared access cell for use by the player.

For a future routing consumer, add typed power/coolant connections with an asset-local position and outward direction, a fitting size, and a fitting envelope. Resolve these against manifest-bound room/cell anchors after the Unity transform. The current ID points at the logical equipment cell and carries no fitting dimensions or transform. Reserve tray/riser attachment metadata separate from the door threshold, walking lanes, leaf swing and access cells. Check cross-floor penetrations and the 1.8 m high, 0.30 m radius Annex capsule in Unity before enabling colliders on generated services.

## Field handoff for Astra

- [PR #23](https://github.com/whkoerner/Containment-Shift/pull/23) isolated Research Wing index 15, seed `0xA96860D51B3AA8F3`, room 15, extraction 19. The scrap valve at local cell (4, 3) blocks the only free route from (2, 6) to (5, 1) when modeled as solid. The service sweep can replay this seed and its graph checks may pass even when the runtime aisle is blocked.
- Use the sampled alternate-power, cross-floor and single-power layouts as inputs to a future Unity clearance integration. Tests of movement through those facilities should remain separate from path planning. Integrate behind the current host-owned coolant model after accepting actual routing mounts and clearance, and avoid treating the proposed alternate service path as a new player repair action without a corresponding gameplay contract.

## Technology adoption

| Technology | Decision and evidence |
|---|---|
| IfcOpenShell and Bonsai | Borrow the equipment–port–connection model now. Offline IFC authoring could also map `IfcSpace` to room semantics, storeys to elevations, and openings to portal metadata. Prototype a single imported room and two equipment ports only when an authored IFC sample can be compared with the same Unity clearances. Keep the game runtime on its existing C# schema. [Port API](https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/system/add_port/index.html) · [Bonsai authoring](https://docs.bonsaibim.org/) |
| Dungeon Architect | Defer an evaluation license. Snap Grid Flow supports prefab assembly, multiple floors, cycles and key/lock mission constraints. The vendor lists seeded builds, a runtime API, full C# source, Unity 6.0–6.5 support and a $300 extension seat under the standard Unity Asset Store EULA. Unity 6000.6.7f1, canonical multiplayer replay and industrial service graphs remain unverified here. A swap would require project-specific manifest, socket, simulation and network adapters. [Snap Grid Flow](https://docs.dungeonarchitect.dev/unity/snap-grid-flow/sgf-introduction/) · [Store listing](https://assetstore.unity.com/packages/tools/utilities/dungeon-architect-53895) |
| WFC and constraints | Keep global topology and objective proof on the existing graph. Consider local wall, tray or fitting selection once the asset library defines compatible socket labels and reserved clearances. Use search to identify valid alternatives under explicitly measured constraints. [WFC reference](https://github.com/mxgmn/WaveFunctionCollapse) |
| FsCheck and Hypothesis | Keep NUnit 3.14 and deterministic parameter sweeps for the current Unity-compatible C# suite. Current FsCheck.NUnit documentation targets NUnit 4. Reconsider FsCheck in an isolated .NET test harness for shrinking malformed inputs if those cases multiply. Try Hypothesis when a real Python schema/parser boundary needs it. This slice uses an exact replay and a hand-minimized crossing fixture without new dependencies. [FsCheck running tests](https://fscheck.github.io/FsCheck/RunningTests) · [Hypothesis quickstart](https://hypothesis.readthedocs.io/en/latest/quickstart.html) |

## Evidence and limitations

[Benchmarks and example seeds](SERVICE_QA_EVIDENCE.md). The implementation is engine-free and integrated into the offline command. Unity compilation, standalone players, Asset Studio integration, multiplayer acceptance, actual service collision and playtesting remain pending. This slice also leaves generation of ventilation, drainage, facility-wide power distribution and new mission families to later milestones. Use the measured equipment skip categories to choose the next change. For Research Wing, choose an independently supported mission or design a versioned pump-room requirement before asking for coolant recovery there.
