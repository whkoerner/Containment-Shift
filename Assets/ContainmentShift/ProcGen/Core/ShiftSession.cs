using System;
using System.Collections.Generic;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    /// <summary>Local, turn-based training adapter. One portal costs a simulated second.</summary>
    public sealed class ShiftSession
    {
        private ShiftRun run;
        public int Room { get; private set; }
        public ulong Index { get; private set; }
        public ulong Seed { get; private set; }
        public CoolingSnapshot State => run.State;
        public CoolingOutcome? Outcome => run.Outcome;
        public bool CanRepair => run.CanRepair;
        public int Exit => run.Layout.Extraction;
        public int Floor => run.Layout.Rooms[Room].Floor * run.Layout.FloorDirection;
        public IEnumerable<int> Neighbours => run.Layout.Connections
            .Where(c => c.IsTraversable && (c.A == Room || c.B == Room))
            .Select(c => c.A == Room ? c.B : c.A).Distinct().OrderBy(i => i);

        private ShiftSession() { }

        public static ShiftSession Start(ulong index, IProcGenPreferences profile)
        {
            var catalog = DefaultCatalog.Create();
            for (int i = 0; i < 32; i++, index++)
            {
                var seed = SeedTree.Facility(SeedTree.Region(1, 0, 0), index);
                var layout = FacilityGenerator.Generate(catalog, "pump_annex", seed).Layout;
                if (layout == null) continue;
                var session = new ShiftSession { Index = index, Seed = seed, Room = layout.Entry };
                if (ShiftRun.TryStart(layout, profile, item => session.Room == item.Room,
                        out session.run) == CoolingPlanIssue.None) return session;
            }
            throw new InvalidOperationException("No supported shift in 32 layouts. Try another index.");
        }

        public int Target(CoolingIntent intent)
        {
            if (!CanRepair && (intent == CoolingIntent.CollectKit || intent == CoolingIntent.PatchMain)) return -1;
            return CoolingSimulation.TryGetTargetKind(intent, out var kind) &&
                run.Stations.TryGetValue(kind, out var item) ? item.Room : -1;
        }

        public int Next(int target)
        {
            var link = run.NextPortal(Room, target);
            return link == null ? Room : link.A == Room ? link.B : link.A;
        }

        public bool Walk(int adjacent)
        {
            if (Outcome.HasValue || !Neighbours.Contains(adjacent)) return false;
            Room = adjacent;
            Wait();
            return true;
        }

        public void Wait()
        {
            for (int i = 0; i < 10; i++) run.Tick();
        }

        public CoolingCommandResult Use(CoolingIntent intent)
        {
            var result = run.Operate(intent, State.Revision);
            if (result == CoolingCommandResult.Applied) run.Tick();
            return result;
        }

        public bool Extract() => run.TryExtract(Room);
    }
}
