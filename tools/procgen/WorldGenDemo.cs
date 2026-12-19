using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using ContainmentShift.ProcGen;

internal static class WorldGenDemo
{
    internal static int Run(string[] args)
    {
        if (args.Length != 3)
        {
            Console.Error.WriteLine("Use --world-demo <facility seed> <report.json> or --world-benchmark <positive count> <report.json>.");
            return 2;
        }

        var registry = ContainmentShiftBiomes.CreateRegistry();
        WorldBiome biome = registry.Get(ContainmentShiftBiomes.Excavation);
        if (args[0] == "--world-benchmark")
        {
            if (!int.TryParse(args[1], out int count) || count < 1 || count > 10000) return 2;
            return Benchmark(biome, count, args[2]);
        }

        ulong seed = Seeds.ParseMasterSeed(args[1]);
        ContentCatalog catalog = biome.CreateCatalog();
        GenerationResult result = FacilityGenerator.Generate(catalog, biome.Id, seed);
        if (!result.Success)
        {
            Console.Error.WriteLine(string.Join(", ", result.RejectedReasons));
            return 1;
        }
        FacilityLayout layout = result.Layout;
        FacilityDamagePlan plan = FacilityDamagePlan.TryCreate(layout, "shaft_fan");
        Room landmark = layout.Rooms.FirstOrDefault(room => room.Archetype == "drill_chamber");
        if (plan == null || landmark == null)
        {
            Console.Error.WriteLine("Seed lacks an optional door, fan or drill chamber: " + Seeds.Hex(seed));
            return 1;
        }

        var state = new FacilityDamage(plan);
        var before = state.Snapshot;
        bool gateInitiallyOpen = state.IsOpen(plan.Gate);
        var gateResult = state.SetBroken(0, plan.Gate.Id, true);
        var ductResult = state.SetBroken(1, plan.ServiceId, true);
        var after = state.Snapshot;
        var repairResult = state.SetBroken(2, plan.ServiceId, false);
        var repaired = state.Snapshot;
        var (gantry, plenum) = LandmarkAssembly.DrillChamber(landmark, layout.FacilitySeed);
        var issues = LayoutValidator.Validate(layout, catalog);
        string mapPath = Path.ChangeExtension(args[2], ".svg");
        File.WriteAllText(mapPath, Draw(layout, plan, landmark, gantry, plenum));

        Write(args[2], new
        {
            schema = 1, biome = biome.Id, biomeVersion = biome.Version, generatorVersion = FacilityGenerator.Version,
            seed = Seeds.Hex(seed), catalogHash = Seeds.Hex(catalog.Hash()), manifestHash = Seeds.Hex(plan.ManifestHash),
            layout.FloorCount, layout.FloorHeightM, layout.FloorDirection,
            layout.Entry, layout.Extraction, layout.Fallback, result.AttemptsUsed, issues,
            landmark = new { room = landmark.Id, landmark.Floor, landmark.CeilingDm, gantry, plenum },
            gate = plan.Gate,
            ventilationRoute = plan.ServicePath.Select(passage =>
            {
                var issue = ServiceMounts.TryPlanAboveDoor(layout, passage, 4, out var mount);
                return new { passage, issue, mount = issue == ServiceMountIssue.None ? (ServiceMount?)mount : null };
            }),
            map = Path.GetFileName(mapPath),
            snapshots = new[] { before, after, repaired }.Select(s => new
            {
                s.Schema, manifestHash = Seeds.Hex(s.ManifestHash), s.Revision, s.GateId, s.DuctId,
                s.GateBroken, s.DuctBroken, s.VentilationAvailable
            }),
            gateInitiallyOpen, gateAfterDamageOpen = state.IsOpen(plan.Gate),
            extractionReachable = state.ReachableRooms()[layout.Extraction],
            commands = new[] { gateResult, ductResult, repairResult }.Select(value => value.ToString())
        });
        return issues.Count == 0 && gateResult == DamageResult.Applied && ductResult == DamageResult.Applied &&
            repairResult == DamageResult.Applied ? 0 : 1;
    }

    private static int Benchmark(WorldBiome biome, int count, string path)
    {
        ContentCatalog catalog = biome.CreateCatalog();
        var cases = new List<(Room room, LandmarkVoxel[] gantry, LandmarkVoxel[] plenum)>();
        var failures = new List<string>();
        var withoutScenario = new List<string>();
        var topologies = new HashSet<ulong>();
        var landmarks = new HashSet<string>();
        var times = new List<double>();
        int fallbacks = 0, replayErrors = 0, roundTripErrors = 0, crossFloorServices = 0;
        for (int i = 0; i < count; i++)
        {
            ulong seed = SeedTree.Facility(SeedTree.Region(1, i % 1000 - 500, i / 1000), (ulong)i);
            long start = Stopwatch.GetTimestamp();
            GenerationResult result = FacilityGenerator.Generate(catalog, biome.Id, seed);
            times.Add(Stopwatch.GetElapsedTime(start).TotalMilliseconds);
            if (!result.Success)
            {
                failures.Add(Seeds.Hex(seed));
                continue;
            }
            FacilityLayout layout = result.Layout;
            if (layout.Fallback) fallbacks++;
            string manifest = Manifest.Serialize(layout);
            if (i % 10 == 0)
            {
                GenerationResult replay = FacilityGenerator.Generate(catalog, biome.Id, seed);
                if (!replay.Success || manifest != Manifest.Serialize(replay.Layout)) replayErrors++;
            }
            var parsed = Manifest.Parse(manifest);
            if (manifest != Manifest.Serialize(parsed) || LayoutValidator.Validate(parsed, catalog).Count != 0)
                roundTripErrors++;
            topologies.Add(LayoutMetrics.Measure(layout, catalog).TopologySignature);
            var plan = FacilityDamagePlan.TryCreate(layout, "shaft_fan");
            if (plan == null)
                withoutScenario.Add(Seeds.Hex(seed));
            else if (plan.ServicePath.Any(passage => passage.Kind == ConnectionKind.Stair))
                crossFloorServices++;
            foreach (Room room in layout.Rooms.Where(room => room.Archetype == "drill_chamber"))
            {
                var shapes = LandmarkAssembly.DrillChamber(room, seed);
                cases.Add((room, shapes.gantry, shapes.plenum));
                landmarks.Add(string.Join(";", shapes.gantry.Select(voxel => $"{voxel.X},{voxel.Y},{voxel.Z}")));
            }
        }

        object Measure(bool voxels)
        {
            bool Fits((Room room, LandmarkVoxel[] gantry, LandmarkVoxel[] plenum) sample) =>
                LandmarkAssembly.Fits(sample.room.Rect.W, sample.room.CeilingDm / 10, sample.room.Rect.D,
                    sample.gantry, sample.plenum, voxels);
            foreach (var sample in cases.Take(500)) Fits(sample);
            const int repetitions = 20;
            int fitCount = 0;
            long allocated = GC.GetAllocatedBytesForCurrentThread();
            long start = Stopwatch.GetTimestamp();
            for (int iteration = 0; iteration < repetitions; iteration++)
                foreach (var sample in cases)
                    if (Fits(sample)) fitCount++;
            long bytes = GC.GetAllocatedBytesForCurrentThread() - allocated;
            double elapsed = Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            return new { candidates = cases.Count, accepted = fitCount / repetitions, repetitions,
                totalMs = elapsed, allocatedBytes = bytes };
        }

        times.Sort();
        Write(path, new
        {
            schema = 1, biome = biome.Id, biomeVersion = biome.Version, generatorVersion = FacilityGenerator.Version,
            catalogHash = Seeds.Hex(catalog.Hash()), masterSeed = 1, count, fallbacks, replayErrors, roundTripErrors,
            typedTopologies = topologies.Count, authoredLandmarkPlacements = landmarks.Count,
            generationMedianMs = times[times.Count / 2], generationP95Ms = times[(int)(times.Count * 0.95)],
            failures, withoutScenario, crossFloorServices,
            rectangleBounds = Measure(false), voxelOccupancy = Measure(true)
        });
        return failures.Count == 0 && replayErrors == 0 && roundTripErrors == 0 && cases.Count != 0 ? 0 : 1;
    }

    private static void Write(string path, object report)
    {
        File.WriteAllText(path, JsonSerializer.Serialize(report, new JsonSerializerOptions
        {
            WriteIndented = true, PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            Converters = { new System.Text.Json.Serialization.JsonStringEnumConverter() }
        }) + "\n");
    }

    private static string Draw(FacilityLayout layout, FacilityDamagePlan plan, Room landmark,
        IReadOnlyList<LandmarkVoxel> gantry, IReadOnlyList<LandmarkVoxel> plenum)
    {
        int minX = layout.Rooms.Min(r => r.Rect.X), minZ = layout.Rooms.Min(r => r.Rect.Z);
        int width = layout.Rooms.Max(r => r.Rect.MaxX) - minX + 8;
        int depth = layout.Rooms.Max(r => r.Rect.MaxZ) - minZ + 24;
        int totalWidth = Math.Max(120, width * layout.FloorCount);
        var svg = new StringBuilder();
        void Add(FormattableString line) => svg.AppendLine(line.ToString(CultureInfo.InvariantCulture));
        double X(Room room) => room.Rect.X - minX + 4 + width * room.Floor;
        double Z(Room room) => room.Rect.Z - minZ + 20;
        (double x, double z) Center(Room room) => (X(room) + room.Rect.W * 0.5, Z(room) + room.Rect.D * 0.5);
        void Edge(FacilityPassage passage, string color, double stroke)
        {
            var a = Center(layout.Rooms[passage.A]);
            var b = Center(layout.Rooms[passage.B]);
            Add($"<line x1='{a.x}' y1='{a.z}' x2='{b.x}' y2='{b.z}' stroke='{color}' stroke-width='{stroke}'><title>{passage.Id}</title></line>");
        }

        Add($"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {totalWidth} {depth}' role='img' font-family='sans-serif'>");
        Add($"<title>Excavation experiment {Seeds.Hex(layout.FacilitySeed)}</title>");
        Add($"<rect width='{totalWidth}' height='{depth}' fill='#111827'/>");
        Add($"<text x='3' y='5' font-size='3' fill='#f8fafc'>Excavation · {Seeds.Hex(layout.FacilitySeed)}</text>");
        Add($"<text x='3' y='10' font-size='2' fill='#f8fafc'>Cyan ventilation · orange breakable shortcut · gold gantry · lilac plenum</text>");
        for (int i = 0; i < layout.FloorCount; i++)
            Add($"<text x='{width * i + 4}' y='16' font-size='2.2' fill='#f8fafc'>Level {i * layout.FloorDirection} · {i * layout.FloorDirection * layout.FloorHeightM} m</text>");
        foreach (Room room in layout.Rooms)
        {
            string fill = room.Archetype == "drill_chamber" ? "#5b4631" : "#263449";
            Add($"<rect x='{X(room)}' y='{Z(room)}' width='{room.Rect.W}' height='{room.Rect.D}' fill='{fill}' stroke='#64748b' stroke-width='.22'><title>{room.Archetype}</title></rect>");
        }
        foreach (FacilityPassage passage in plan.Passages.Where(passage => passage.Kind == ConnectionKind.Door))
            Edge(passage, "#94a3b8", .24);
        foreach (FacilityPassage passage in plan.ServicePath.Where(passage => passage.Kind == ConnectionKind.Door))
            Edge(passage, "#67e8f9", .60);
        Edge(plan.Gate, "#fb923c", .75);
        foreach (LandmarkVoxel cell in gantry)
            Add($"<rect x='{X(landmark) + cell.X}' y='{Z(landmark) + cell.Z}' width='1' height='1' fill='#fde047'/>");
        foreach (LandmarkVoxel cell in plenum)
            Add($"<rect x='{X(landmark) + cell.X}' y='{Z(landmark) + cell.Z}' width='1' height='1' fill='#c4b5fd'/>");
        foreach (Room room in layout.Rooms)
        {
            var p = Center(room);
            string label = room.Role == RoomRole.Stair ? "S" + room.Id + "↔" + room.StairPartner
                : room.Id == layout.Entry ? "Entry" : room.Id == layout.Extraction ? "Lift"
                : room.Id == landmark.Id ? "Drill" : room.Id.ToString(CultureInfo.InvariantCulture);
            Add($"<text x='{p.x}' y='{p.z + .5}' font-size='1.45' text-anchor='middle' fill='#f8fafc' stroke='#111827' stroke-width='.28' paint-order='stroke'>{label}</text>");
        }
        svg.AppendLine("</svg>");
        return svg.ToString();
    }
}
