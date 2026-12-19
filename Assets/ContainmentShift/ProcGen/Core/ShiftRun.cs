using System;
using System.Collections.Generic;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    /// <summary>One local host shift. The adapter supplies a trusted reach test and the actor's room.
    /// The planner, profile, graph and command revisions stay authoritative.</summary>
    public sealed class ShiftRun
    {
        private readonly CoolingSimulation simulation;
        private readonly CoolingMission mission;
        public FacilityLayout Layout { get; }
        public IReadOnlyDictionary<CoolingNodeKind, PlacedItem> Stations { get; }
        public CoolingSnapshot State => simulation.Snapshot;
        public CoolingOutcome? Outcome { get; private set; }
        public bool CanRepair => mission.VerifiedRoutes.Contains(CoolingRoute.PatchMain);

        private ShiftRun(FacilityLayout layout, CoolingMission plan, Func<PlacedItem, bool> inReach)
        {
            Layout = layout;
            mission = plan;
            var locations = layout.Items.Where(item => item.Kind == ItemKind.Equipment)
                .ToDictionary(item => FormattableString.Invariant($"room/{item.Room}/cell/{item.X}/{item.Z}"));
            // Bind to the concrete cell, never the first object with the same name.
            var stations = new Dictionary<CoolingNodeKind, PlacedItem>();
            var access = new Dictionary<string, PlacedItem>(StringComparer.Ordinal);
            foreach (var node in plan.Graph.Nodes.Values)
            {
                var item = locations[node.Id.Substring(0, node.Id.LastIndexOf('/'))];
                stations.Add(node.Kind, item);
                access.Add(node.Id, item);
            }
            Stations = new System.Collections.ObjectModel.ReadOnlyDictionary<CoolingNodeKind, PlacedItem>(stations);
            simulation = new CoolingSimulation(plan.Graph, true,
                (actor, id) => actor == 0 && access.TryGetValue(id, out var item) && inReach(item));
            simulation.Advance();
        }

        /// <summary>Call only with a successfully generated or independently validated manifest.</summary>
        public static CoolingPlanIssue TryStart(FacilityLayout layout, IProcGenPreferences profile,
            Func<PlacedItem, bool> inReach, out ShiftRun run)
        {
            if (inReach == null) throw new ArgumentNullException(nameof(inReach));
            run = null;
            var cal = ProcGenCalibration.Default;
            var issue = CoolingMissionPlanner.TryBind(layout, profile, cal, out var graph);
            if (issue != CoolingPlanIssue.None) return issue;
            issue = CoolingMissionPlanner.TryPlan(layout, graph, profile, cal, out var mission, out _);
            if (issue == CoolingPlanIssue.None) run = new ShiftRun(layout, mission, inReach);
            return issue;
        }

        public void Tick()
        {
            if (!Outcome.HasValue) simulation.Advance();
        }

        public CoolingCommandResult Operate(CoolingIntent intent, long observedRevision)
        {
            if (Outcome.HasValue) return CoolingCommandResult.Inaccessible;
            if (!CoolingSimulation.TryGetTargetKind(intent, out var kind) ||
                !mission.Graph.Nodes.TryGetValue(kind, out var target) ||
                (!CanRepair && (intent == CoolingIntent.CollectKit || intent == CoolingIntent.PatchMain)))
                return CoolingCommandResult.WrongTarget;
            return simulation.Apply(0, new CoolingCommand(intent, target.Id, observedRevision));
        }

        public bool TryExtract(int room)
        {
            // A just-applied command may have invalidated the last tick's stable reading.
            if (Outcome.HasValue || State.Revision != simulation.CommandRevision ||
                !mission.CanExtract(room, State)) return false;
            Outcome = mission.CaptureOutcome(room, State);
            return true;
        }

        /// <summary>Next openable portal on a shortest room route. Local stage directions only.</summary>
        public Connection NextPortal(int room, int target)
        {
            if (room == target || room < 0 || room >= Layout.Rooms.Count ||
                target < 0 || target >= Layout.Rooms.Count) return null;
            int[] distance = FacilityGenerator.Distances(Layout, target);
            if (distance[room] <= 0) return null;
            foreach (var link in Layout.Connections)
            {
                if (!link.IsTraversable) continue;
                int other = link.A == room ? link.B : link.B == room ? link.A : -1;
                if (other >= 0 && distance[other] == distance[room] - 1) return link;
            }
            return null;
        }
    }
}
