using System;

namespace ContainmentShift.ProcGen
{
    public enum CoolingIntent { Energize, Deenergize, OpenMain, OpenBypass, CloseValve, CollectKit, PatchMain, ResetProcess }
    public enum CoolingCommandResult
    {
        Applied, InvalidActor, StaleRevision, WrongTarget, Inaccessible, NoChange, MissingTool, Unsafe
    }

    [Flags]
    public enum CoolingAlarm { None = 0, NoPower = 1, LowFlow = 2, Leak = 4, Overheat = 8, ProcessTripped = 16 }

    public readonly struct CoolingCommand
    {
        public CoolingCommand(CoolingIntent intent, string targetId, long expectedRevision)
        {
            Intent = intent;
            TargetId = targetId;
            ExpectedRevision = expectedRevision;
        }
        public CoolingIntent Intent { get; }
        public string TargetId { get; }
        public long ExpectedRevision { get; }
    }

    public readonly struct CoolingSnapshot
    {
        internal CoolingSnapshot(long tick, long revision, bool powered, CoolantRouting routing, bool damaged,
            bool tripped, bool hasKit, int inventory, int spilled, int flow, int storedHeat, int heatAdded,
            int heatRejected, CoolingAlarm alarms)
        {
            Tick = tick;
            Revision = revision;
            PumpPowered = powered;
            Routing = routing;
            MainDamaged = damaged;
            ProcessTripped = tripped;
            HasRepairKit = hasKit;
            InventoryMl = inventory;
            SpilledMl = spilled;
            FlowMlPerTick = flow;
            StoredHeatJ = storedHeat;
            HeatAddedJ = heatAdded;
            HeatRejectedJ = heatRejected;
            Alarms = alarms;
        }

        public long Tick { get; }
        public long Revision { get; }
        public bool PumpPowered { get; }
        public CoolantRouting Routing { get; }
        public bool MainDamaged { get; }
        public bool ProcessTripped { get; }
        public bool HasRepairKit { get; }
        public int InventoryMl { get; }
        public int SpilledMl { get; }
        public int FlowMlPerTick { get; }
        public int StoredHeatJ { get; }
        public int HeatAddedJ { get; }
        public int HeatRejectedJ { get; }
        public CoolingAlarm Alarms { get; }
        public bool HasStableCooling => Tick > 0 && !ProcessTripped && Alarms == CoolingAlarm.None;
    }

    /// <summary>Single-writer host model. Every Advance is 100 ms of game time.
    /// The closed loop uses millilitres per tick, joules of heat above ambient, and integer energy bookkeeping.
    /// </summary>
    public sealed class CoolingSimulation
    {
        public const int TicksPerSecond = 10;
        public const int InitialInventoryMl = 16000;
        public const int ReserveMl = 2800;
        public const int WarnHeatJ = 8000;
        public const int TripHeatJ = 12000;
        public const int MinimumFlowMlPerTick = 150;

        private readonly Func<ulong, string, bool> canOperate;
        private int inventory = InitialInventoryMl, spilled, heat;
        private bool breaker = true, damaged, tripped, hasKit, kitCollected;
        private CoolantRouting routing = CoolantRouting.Main;
        private long tick, revision;

        public CoolingSimulation(CoolingGraph graph, bool mainStartsDamaged, Func<ulong, string, bool> canOperate)
        {
            Graph = graph ?? throw new ArgumentNullException(nameof(graph));
            this.canOperate = canOperate ?? throw new ArgumentNullException(nameof(canOperate));
            damaged = mainStartsDamaged;
            Snapshot = new CoolingSnapshot(0, 0, false, routing, damaged, false, false, inventory, 0, 0, 0,
                0, 0, CoolingAlarm.LowFlow);
        }

        public CoolingGraph Graph { get; }
        public long CommandRevision => revision;
        public CoolingSnapshot Snapshot { get; private set; }

        // Actor ID 0 is valid (NGO's host). The trusted adapter handles identity, connection, range and visibility.
        public CoolingCommandResult Apply(ulong actor, CoolingCommand command)
        {
            if (actor == ulong.MaxValue) return CoolingCommandResult.InvalidActor;
            if (command.ExpectedRevision != revision) return CoolingCommandResult.StaleRevision;
            if (!TryGetTargetKind(command.Intent, out var kind) || !Graph.Nodes.TryGetValue(kind, out var node) ||
                !string.Equals(node.Id, command.TargetId, StringComparison.Ordinal))
                return CoolingCommandResult.WrongTarget;
            if (!canOperate(actor, node.Id)) return CoolingCommandResult.Inaccessible;

            switch (command.Intent)
            {
                case CoolingIntent.Energize:
                case CoolingIntent.Deenergize:
                    bool desiredPower = command.Intent == CoolingIntent.Energize;
                    if (desiredPower == breaker) return CoolingCommandResult.NoChange;
                    breaker = desiredPower;
                    break;
                case CoolingIntent.OpenMain:
                case CoolingIntent.OpenBypass:
                case CoolingIntent.CloseValve:
                    var desiredRoute = command.Intent == CoolingIntent.OpenMain ? CoolantRouting.Main :
                        command.Intent == CoolingIntent.OpenBypass ? CoolantRouting.Bypass : CoolantRouting.Closed;
                    if (desiredRoute == routing) return CoolingCommandResult.NoChange;
                    routing = desiredRoute;
                    break;
                case CoolingIntent.CollectKit:
                    if (kitCollected) return CoolingCommandResult.NoChange;
                    kitCollected = hasKit = true;
                    break;
                case CoolingIntent.PatchMain:
                    if (!damaged) return CoolingCommandResult.NoChange;
                    if (!hasKit) return CoolingCommandResult.MissingTool;
                    if (breaker && routing == CoolantRouting.Main) return CoolingCommandResult.Unsafe;
                    hasKit = damaged = false;
                    break;
                case CoolingIntent.ResetProcess:
                    if (!tripped) return CoolingCommandResult.NoChange;
                    if (heat >= WarnHeatJ || AvailableFlow() < MinimumFlowMlPerTick || MainLeaks())
                        return CoolingCommandResult.Unsafe;
                    tripped = false;
                    break;
            }
            revision++;
            return CoolingCommandResult.Applied;
        }

        public CoolingSnapshot Advance()
        {
            tick++;
            int leak = MainLeaks() ? Math.Min(220, inventory - ReserveMl) : 0;
            spilled += leak;
            inventory -= leak;
            int flow = AvailableFlow();
            int added = tripped ? 0 : 1200;
            int rejected = Math.Min(heat + added, flow * 8);
            heat += added - rejected;
            if (!tripped && heat >= TripHeatJ)
            {
                tripped = true;
                revision++;
            }

            CoolingAlarm alarm = CoolingAlarm.None;
            if (!breaker) alarm |= CoolingAlarm.NoPower;
            if (flow < MinimumFlowMlPerTick) alarm |= CoolingAlarm.LowFlow;
            if (MainLeaks()) alarm |= CoolingAlarm.Leak;
            if (heat >= WarnHeatJ) alarm |= CoolingAlarm.Overheat;
            if (tripped) alarm |= CoolingAlarm.ProcessTripped;
            Snapshot = new CoolingSnapshot(tick, revision, breaker, routing, damaged, tripped, hasKit, inventory,
                spilled, flow, heat, added, rejected, alarm);
            return Snapshot;
        }

        private bool MainLeaks() => breaker && damaged && routing == CoolantRouting.Main;

        private int AvailableFlow()
        {
            if (!breaker || routing == CoolantRouting.Closed) return 0;
            if (routing == CoolantRouting.Bypass)
                return Math.Min(inventory, Graph.BypassFlowMlPerTick);
            return Math.Min(inventory, damaged ? 45 : 300);
        }

        /// <summary>Returns the station kind a host or UI adapter should bind for this intent.</summary>
        public static bool TryGetTargetKind(CoolingIntent intent, out CoolingNodeKind kind)
        {
            switch (intent)
            {
                case CoolingIntent.Energize:
                case CoolingIntent.Deenergize:
                    kind = CoolingNodeKind.Breaker; return true;
                case CoolingIntent.OpenMain:
                case CoolingIntent.OpenBypass:
                case CoolingIntent.CloseValve:
                    kind = CoolingNodeKind.Valve; return true;
                case CoolingIntent.CollectKit:
                    kind = CoolingNodeKind.RepairKit; return true;
                case CoolingIntent.PatchMain:
                    kind = CoolingNodeKind.MainLine; return true;
                case CoolingIntent.ResetProcess:
                    kind = CoolingNodeKind.Gauge; return true;
                default:
                    kind = default; return false;
            }
        }
    }
}
