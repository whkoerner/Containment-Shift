using System;
using System.Collections.Generic;
using System.Linq;
using System.Globalization;

namespace ContainmentShift.ProcGen
{
    public enum CoolingRoute { BypassMain, PatchMain }
    public enum CoolingPlanIssue
    {
        None, LayoutOutsideBudget, InaccessibleEquipment, MissingEquipment, MissingTool,
        BlockedExtraction, ImpossibleRepair, TickBudgetExceeded
    }

    public readonly struct CoolingRouteCheck
    {
        internal CoolingRouteCheck(CoolingRoute route, CoolingPlanIssue issue, int ticks)
        {
            Route = route;
            Issue = issue;
            Ticks = ticks;
        }
        public CoolingRoute Route { get; }
        public CoolingPlanIssue Issue { get; }
        public int Ticks { get; }
        public bool Possible => Issue == CoolingPlanIssue.None;
    }

    public sealed class CoolingMission
    {
        internal CoolingMission(CoolingGraph graph, int extractionRoom, CoolingRoute[] routes)
        {
            Graph = graph;
            ExtractionRoom = extractionRoom;
            VerifiedRoutes = Array.AsReadOnly(routes);
        }

        public CoolingGraph Graph { get; }
        public int ExtractionRoom { get; }
        public IReadOnlyList<CoolingRoute> VerifiedRoutes { get; }
        public bool CanExtract(int playerRoom, CoolingSnapshot snapshot) =>
            playerRoom == ExtractionRoom && snapshot.HasStableCooling;

        public CoolingOutcome CaptureOutcome(int playerRoom, CoolingSnapshot snapshot)
        {
            if (!CanExtract(playerRoom, snapshot))
                throw new InvalidOperationException("Cooling and extraction are required before recording an outcome.");
            // A campaign save can persist this record with the run ID. Reapplying the same outcome is a set operation.
            return new CoolingOutcome(snapshot.MainDamaged, snapshot.SpilledMl);
        }
    }

    public readonly struct CoolingOutcome
    {
        internal CoolingOutcome(bool mainStillDamaged, int spilledMl)
        {
            MainStillDamaged = mainStillDamaged;
            SpilledMl = spilledMl;
        }
        public bool MainStillDamaged { get; }
        public int SpilledMl { get; }
        public bool OptionalRepairComplete => !MainStillDamaged;

        public string ToCanonicalRecord() =>
            FormattableString.Invariant($"CSCOOL 1 {(MainStillDamaged ? 1 : 0)} {SpilledMl}");

        public static CoolingOutcome ParseRecord(string text)
        {
            if (text == null || text.Length > 32)
                throw new FormatException("Invalid cooling outcome record length.");
            string[] parts = text.Split(' ');
            if (parts.Length != 4 || parts[0] != "CSCOOL" || parts[1] != "1" ||
                (parts[2] != "0" && parts[2] != "1") ||
                !int.TryParse(parts[3], NumberStyles.None, CultureInfo.InvariantCulture, out int spill) ||
                spill > CoolingSimulation.InitialInventoryMl - CoolingSimulation.ReserveMl)
                throw new FormatException("Invalid or incompatible cooling outcome record.");
            var outcome = new CoolingOutcome(parts[2] == "1", spill);
            if (!string.Equals(outcome.ToCanonicalRecord(), text, StringComparison.Ordinal))
                throw new FormatException("Cooling outcome record is not canonical.");
            return outcome;
        }
    }

    /// <summary>Projects the validated CSPG layout onto a separately versioned engineering overlay.</summary>
    public static class CoolingMissionPlanner
    {
        public const int OverlayVersion = 1;
        public const int MaxRooms = 256, MaxConnections = 2048, MaxItems = 8192;
        public const int MaxProofTicks = 180;

        public static CoolingPlanIssue TryBind(FacilityLayout layout, IProcGenPreferences preferences,
            ProcGenCalibration calibration, out CoolingGraph graph)
        {
            graph = null;
            if (!WithinBudget(layout)) return CoolingPlanIssue.LayoutOutsideBudget;
            if (preferences == null) throw new ArgumentNullException(nameof(preferences));
            if (calibration == null) throw new ArgumentNullException(nameof(calibration));

            var equipment = layout.Items.Where(IsEquipment)
                .OrderBy(item => item.Room).ThenBy(item => item.Z).ThenBy(item => item.X).ToArray();
            var valves = FirstByRoom(equipment, "valve_manifold");
            var gauges = FirstByRoom(equipment, "pressure_gauge");
            var pump = equipment.FirstOrDefault(item => item.DefId == "pump" &&
                valves.ContainsKey(item.Room) && gauges.ContainsKey(item.Room));
            var breaker = equipment.FirstOrDefault(item => item.DefId == "breaker_panel");
            if (pump == null || breaker == null)
                return CoolingPlanIssue.MissingEquipment;

            int breadth = ProcGenCalibration.CatalogBreadth(preferences.GetRating("fluid_variation"),
                1, calibration.CoolantCatalogLimit);
            var random = new Rng(Seeds.Derive(layout.FacilitySeed, "infrastructure/cooling-v1"));
            var variant = (CoolingVariant)random.Range(0, breadth);
            var valve = valves[pump.Room];
            var gauge = gauges[pump.Room];
            var nodes = new List<CoolingNode>
            {
                Node(CoolingNodeKind.Supply, breaker, "supply"),
                Node(CoolingNodeKind.Breaker, breaker, "breaker"),
                Node(CoolingNodeKind.Reservoir, pump, "reservoir"),
                Node(CoolingNodeKind.Pump, pump, "pump"),
                Node(CoolingNodeKind.Valve, valve, "valve"),
                Node(CoolingNodeKind.MainLine, valve, "main"),
                Node(CoolingNodeKind.Bypass, valve, "bypass"),
                Node(CoolingNodeKind.Exchanger, pump, "exchanger"),
                Node(CoolingNodeKind.Gauge, gauge, "gauge")
            };
            var toolRack = equipment.FirstOrDefault(item => item.DefId == "tool_rack");
            if (toolRack != null) nodes.Add(Node(CoolingNodeKind.RepairKit, toolRack, "repair-kit"));
            graph = new CoolingGraph(variant, nodes);
            return CoolingPlanIssue.None;
        }

        // Pass current traversable links when a mission variation closes passages. The base layout is not mutated.
        public static CoolingPlanIssue TryPlan(FacilityLayout layout, CoolingGraph graph, IProcGenPreferences preferences,
            ProcGenCalibration calibration, out CoolingMission mission, out IReadOnlyList<CoolingRouteCheck> checks,
            Func<Connection, bool> passageOpen = null)
        {
            mission = null;
            checks = Array.Empty<CoolingRouteCheck>();
            if (!WithinBudget(layout)) return CoolingPlanIssue.LayoutOutsideBudget;
            if (graph == null) throw new ArgumentNullException(nameof(graph));
            if (preferences == null) throw new ArgumentNullException(nameof(preferences));
            if (calibration == null) throw new ArgumentNullException(nameof(calibration));

            var reachable = Reachable(layout, passageOpen);
            if (!reachable.Contains(layout.Extraction)) return CoolingPlanIssue.BlockedExtraction;
            if (!reachable.Contains(graph.Nodes[CoolingNodeKind.Gauge].Room))
                return CoolingPlanIssue.InaccessibleEquipment;
            var bypass = ProveRoute(graph, reachable, CoolingRoute.BypassMain);
            var repair = ProveRoute(graph, reachable, CoolingRoute.PatchMain);
            checks = Array.AsReadOnly(new[] { bypass, repair });

            // Essential recovery still gets one valid plan even if the profile requests minimal variety.
            int count = ProcGenCalibration.EligibleVariants(preferences.GetRating("engineering_solutions"),
                1, calibration.SolutionLimit);
            count = ProcGenCalibration.EligibleVariants(preferences.GetRating("alternative_completion"), 1, count);
            var routes = checks.Where(check => check.Possible).Take(count).Select(check => check.Route).ToArray();
            if (routes.Length == 0) return bypass.Issue;
            mission = new CoolingMission(graph, layout.Extraction, routes);
            return CoolingPlanIssue.None;
        }

        private static CoolingRouteCheck ProveRoute(CoolingGraph graph, HashSet<int> reachable, CoolingRoute route)
        {
            var simulation = new CoolingSimulation(graph, true, (_, id) =>
                graph.Nodes.Values.Any(node => node.Id == id && reachable.Contains(node.Room)));
            // A late response must still work once the leaking main has emptied down to its passive reserve.
            const int initialTicks = 70;
            for (int i = 0; i < initialTicks; i++) simulation.Advance();
            var routeSteps = route == CoolingRoute.BypassMain
                ? new[] { CoolingIntent.OpenBypass }
                : new[] { CoolingIntent.CollectKit, CoolingIntent.CloseValve, CoolingIntent.PatchMain, CoolingIntent.OpenMain };
            foreach (var step in routeSteps)
            {
                CoolingSimulation.TryGetTargetKind(step, out var kind);
                if (!graph.Nodes.TryGetValue(kind, out var node))
                    return new CoolingRouteCheck(route, CoolingPlanIssue.MissingTool, initialTicks);
                var command = new CoolingCommand(step, node.Id, simulation.CommandRevision);
                var result = simulation.Apply(0, command);
                if (result != CoolingCommandResult.Applied)
                {
                    var issue = result == CoolingCommandResult.Inaccessible ? CoolingPlanIssue.InaccessibleEquipment :
                        CoolingPlanIssue.ImpossibleRepair;
                    return new CoolingRouteCheck(route, issue, initialTicks);
                }
            }
            for (int i = initialTicks + 1; i <= MaxProofTicks; i++)
            {
                var snapshot = simulation.Advance();
                if (snapshot.ProcessTripped && snapshot.StoredHeatJ < CoolingSimulation.WarnHeatJ)
                {
                    string id = graph.Nodes[CoolingNodeKind.Gauge].Id;
                    var result = simulation.Apply(0, new CoolingCommand(CoolingIntent.ResetProcess, id, simulation.CommandRevision));
                    if (result != CoolingCommandResult.Applied)
                        return new CoolingRouteCheck(route, CoolingPlanIssue.ImpossibleRepair, i);
                }
                if (snapshot.HasStableCooling) return new CoolingRouteCheck(route, CoolingPlanIssue.None, i);
            }
            return new CoolingRouteCheck(route, CoolingPlanIssue.TickBudgetExceeded, MaxProofTicks);
        }

        private static Dictionary<int, PlacedItem> FirstByRoom(IEnumerable<PlacedItem> equipment, string id) =>
            equipment.Where(item => item.DefId == id).GroupBy(item => item.Room)
                .ToDictionary(group => group.Key, group => group.First());

        private static bool IsEquipment(PlacedItem item) => item != null && item.Kind == ItemKind.Equipment;
        // Room access and free equipment cell come from the upstream independent LayoutValidator.
        private static bool WithinBudget(FacilityLayout layout) => layout != null && layout.Rooms.Count <= MaxRooms &&
            layout.Connections.Count <= MaxConnections && layout.Items.Count <= MaxItems;

        private static CoolingNode Node(CoolingNodeKind kind, PlacedItem item, string port) =>
            new CoolingNode(kind, FormattableString.Invariant($"room/{item.Room}/cell/{item.X}/{item.Z}/{port}"), item.Room);

        private static HashSet<int> Reachable(FacilityLayout layout, Func<Connection, bool> passageOpen)
        {
            var neighbors = layout.Rooms.ToDictionary(room => room.Id, _ => new List<int>());
            var seen = new HashSet<int>();
            if (!neighbors.ContainsKey(layout.Entry)) return seen;
            foreach (var link in layout.Connections)
            {
                if (!link.IsTraversable || (passageOpen != null && !passageOpen(link))) continue;
                if (neighbors.TryGetValue(link.A, out var a) && neighbors.TryGetValue(link.B, out var b))
                {
                    a.Add(link.B);
                    b.Add(link.A);
                }
            }
            var visit = new Queue<int>();
            seen.Add(layout.Entry);
            visit.Enqueue(layout.Entry);
            while (visit.Count > 0)
                foreach (int next in neighbors[visit.Dequeue()])
                    if (seen.Add(next)) visit.Enqueue(next);
            return seen;
        }
    }
}
