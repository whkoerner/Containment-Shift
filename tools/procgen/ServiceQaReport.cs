using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using ContainmentShift.ProcGen;

internal sealed class ServiceQaReport
{
    private readonly ProcGenProfile profile;
    private readonly ProcGenCalibration calibration = ProcGenCalibration.Default;
    private readonly List<object> summaries = new();
    private readonly List<object> failures = new();
    private readonly List<object> samples = new();
    private readonly Dictionary<string, (FacilityLayout layout, CoolingServiceRoute route)> previews = new();
    private readonly HashSet<(string, string)> sampled = new();
    private readonly string reportPath;

    public ServiceQaReport(string path)
    {
        reportPath = path;
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("ProcGenOwnerProfile");
        using var reader = new StreamReader(stream);
        profile = ProcGenProfile.LoadDefault(reader.ReadToEnd());
    }

    internal sealed class Results
    {
        public int MissingEquipment, Bound, Solvable, DualSolutions, Planned, CrossRoom, CrossFloor, AlternatePower;
        public int DistinctShapes, DistinctTypedTopologies, MultipleExtractionRoutes, LayoutsWithLoops;
        public int GenerationFailures, Fallbacks, ValidLayouts, DeterminismFailures, RoundTripFailures;
        public int MaxPowerHops;
        public double GenerationP50Ms, GenerationP95Ms;
        public double RoutingMs;
        public SortedDictionary<string, int> MissingEquipmentCauses = new(StringComparer.Ordinal);
    }

    internal void AddLayout(Results stats, FacilityLayout layout, int? index, ulong manifestHash)
    {
        string hash = Seeds.Hex(manifestHash);
        var bound = CoolingMissionPlanner.TryBind(layout, profile, calibration, out var graph);
        if (bound == CoolingPlanIssue.MissingEquipment)
        {
            stats.MissingEquipment++;
            var equipment = layout.Items.Where(item => item.Kind == ItemKind.Equipment).ToLookup(item => item.DefId, item => item.Room);
            var completePumpRooms = equipment["pump"].Intersect(equipment["valve_manifold"]).Intersect(equipment["pressure_gauge"]);
            string cause = equipment["breaker_panel"].Any()
                ? "missing_co_located_pump_controls" : completePumpRooms.Any()
                    ? "missing_breaker" : "missing_breaker_and_pump_controls";
            stats.MissingEquipmentCauses.TryGetValue(cause, out int count);
            stats.MissingEquipmentCauses[cause] = count + 1;
            if (sampled.Add((layout.Archetype, cause)))
                samples.Add(new { layout.Archetype, index, seed = Seeds.Hex(layout.FacilitySeed), manifestHash = hash, category = cause });
            return;
        }
        if (bound != CoolingPlanIssue.None)
        {
            AddFailure(layout.Archetype, index, layout.FacilitySeed, "cooling_bind", bound.ToString(), hash);
            return;
        }

        stats.Bound++;
        var missionIssue = CoolingMissionPlanner.TryPlan(layout, graph, profile, calibration, out var mission, out _);
        if (missionIssue == CoolingPlanIssue.None)
        {
            stats.Solvable++;
            if (mission.VerifiedRoutes.Count > 1) stats.DualSolutions++;
        }
        else
            AddFailure(layout.Archetype, index, layout.FacilitySeed, "cooling_solution", missionIssue.ToString(), hash);

        long start = Stopwatch.GetTimestamp();
        var routeIssue = CoolingServiceRoutes.TryPlan(layout, graph, out var routes);
        stats.RoutingMs += Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        if (routeIssue != CoolingServiceRouteIssue.None)
        {
            AddFailure(layout.Archetype, index, layout.FacilitySeed, "service_route", routeIssue.ToString(), hash);
            return;
        }

        stats.Planned++;
        var power = routes.Single(route => route.Link.From == CoolingNodeKind.Breaker);
        bool crossFloor = power.Primary.Any(c => c.Kind == ConnectionKind.Stair);
        if (power.Primary.Count > 0) stats.CrossRoom++;
        if (crossFloor) stats.CrossFloor++;
        if (power.Alternate.Count > 0) stats.AlternatePower++;
        stats.MaxPowerHops = Math.Max(stats.MaxPowerHops, power.Primary.Count);

        if (power.Primary.Count == 0) return;
        string category = power.Alternate.Count > 0 ? "alternate_power" : crossFloor ? "cross_floor_power" : "single_power";
        if (!sampled.Add((layout.Archetype, category))) return;
        samples.Add(new
        {
            layout.Archetype, index, seed = Seeds.Hex(layout.FacilitySeed), manifestHash = hash, category,
            variant = graph.Variant.ToString(), routes
        });
        if (!previews.TryGetValue(layout.Archetype, out var existing) ||
            (existing.route.Alternate.Count == 0 && power.Alternate.Count > 0))
            previews[layout.Archetype] = (layout, power);
    }

    internal void AddFailure(string archetype, int? index, ulong seed, string category, string detail, string manifestHash = null)
    {
        failures.Add(new { archetype, index, seed = Seeds.Hex(seed), category, detail, manifestHash });
    }

    internal int FailureCount => failures.Count;

    internal void Complete(Results stats, VarietyReport report, int nondeterministic, int roundTripFailures)
    {
        stats.GenerationFailures = report.Failed;
        stats.Fallbacks = report.FallbackUsed;
        stats.ValidLayouts = report.Succeeded;
        stats.DeterminismFailures = nondeterministic;
        stats.RoundTripFailures = roundTripFailures;
        stats.DistinctShapes = report.Features.Select(f => f.ShapeSignature).Distinct().Count();
        stats.DistinctTypedTopologies = report.Features.Select(f => f.TopologySignature).Distinct().Count();
        stats.MultipleExtractionRoutes = report.Features.Count(f => f.Routes >= 2);
        stats.LayoutsWithLoops = report.Features.Count(f => f.Loops > 0);
        var timings = report.Millis.OrderBy(x => x).ToArray();
        stats.GenerationP50Ms = timings[(int)(timings.Length * 0.50)];
        stats.GenerationP95Ms = timings[(int)(timings.Length * 0.95)];
        summaries.Add(new { report.Archetype, report.Seeds, stats });
    }

    internal void Write(ContentCatalog catalog, ulong master, int count, string caseSeed)
    {
        var visuals = new List<string>();
        foreach (var pair in previews)
        {
            string svgPath = Path.ChangeExtension(reportPath, null) + "-" + pair.Key + ".svg";
            File.WriteAllText(svgPath, Draw(pair.Value.layout, pair.Value.route));
            visuals.Add(Path.GetFileName(svgPath));
        }

        var report = new
        {
            schemaVersion = 1,
            generatorVersion = FacilityGenerator.Version, catalogVersion = catalog.Version, catalogHash = Seeds.Hex(catalog.Hash()),
            masterSeed = caseSeed == null ? Seeds.Hex(master) : null, seedsPerArchetype = count, caseSeed,
            profileHash = profile.Sha256, calibrationHash = calibration.Sha256,
            coolingOverlayVersion = CoolingMissionPlanner.OverlayVersion, serviceRoutingVersion = CoolingServiceRoutes.Version,
            summaries, failures, samples, visuals
        };
        var options = new JsonSerializerOptions
        {
            WriteIndented = true, IncludeFields = true, PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        };
        options.Converters.Add(new JsonStringEnumConverter());
        File.WriteAllText(reportPath, JsonSerializer.Serialize(report, options) + "\n");
    }

    private static string Draw(FacilityLayout layout, CoolingServiceRoute route)
    {
        int minX = layout.Rooms.Min(r => r.Rect.X), minZ = layout.Rooms.Min(r => r.Rect.Z);
        int width = layout.Rooms.Max(r => r.Rect.MaxX) - minX + 8;
        int depth = layout.Rooms.Max(r => r.Rect.MaxZ) - minZ + 12;
        var sb = new StringBuilder();
        void Add(FormattableString line) => sb.AppendLine(line.ToString(CultureInfo.InvariantCulture));
        int svgWidth = Math.Max(105, width * layout.FloorCount);
        Add($"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {svgWidth} {depth + 9}' role='img' font-family='sans-serif'>");
        Add($"<title>{layout.Archetype} {Seeds.Hex(layout.FacilitySeed)} service path</title>");
        Add($"<rect width='{svgWidth}' height='{depth + 9}' fill='#111827'/>");
        Add($"<text x='2' y='4' fill='#f8fafc' font-size='2.2'>{layout.Archetype} · {Seeds.Hex(layout.FacilitySeed)}</text>");
        Add($"<text x='2' y='8' fill='#cbd5e1' font-size='1.5'>Breaker (B) to pump (P) · primary yellow · alternate cyan · room graph</text>");

        double X(Room r) => r.Rect.X - minX + 4 + width * r.Floor;
        double Z(Room r) => r.Rect.Z - minZ + 16;
        var rooms = layout.Rooms.ToDictionary(room => room.Id);
        (double x, double z) Center(Room r) => (X(r) + r.Rect.W * 0.5, Z(r) + r.Rect.D * 0.5);
        void Line(int from, int to, string color, double thickness)
        {
            var a = Center(rooms[from]);
            var b = Center(rooms[to]);
            Add($"<line x1='{a.x}' y1='{a.z}' x2='{b.x}' y2='{b.z}' stroke='{color}' stroke-width='{thickness}'/>");
        }
        for (int floor = 0; floor < layout.FloorCount; floor++)
            Add($"<text x='{floor * width + 4}' y='13' fill='#cbd5e1' font-size='1.7'>Floor {floor * layout.FloorDirection}</text>");
        foreach (Room room in layout.Rooms)
            Add($"<rect x='{X(room)}' y='{Z(room)}' width='{room.Rect.W}' height='{room.Rect.D}' fill='#263449' stroke='#64748b' stroke-width='.2'/>");
        foreach (Connection link in layout.Connections.Where(link => link.IsTraversable))
            Line(link.A, link.B, "#64748b", .24);
        foreach (var crossing in route.Primary) Line(crossing.FromRoom, crossing.ToRoom, "#fde047", .60);
        foreach (var crossing in route.Alternate) Line(crossing.FromRoom, crossing.ToRoom, "#67e8f9", .55);
        foreach (Room room in layout.Rooms)
        {
            var p = Center(room);
            string label = room.Id == route.From.Room ? "B" : room.Id == route.To.Room ? "P" : room.Id.ToString(CultureInfo.InvariantCulture);
            Add($"<text x='{p.x}' y='{p.z + .55}' text-anchor='middle' fill='#f8fafc' stroke='#111827' stroke-width='.28' paint-order='stroke' font-size='1.35'><title>{room.Archetype}</title>{label}</text>");
        }
        sb.AppendLine("</svg>");
        return sb.ToString();
    }
}
