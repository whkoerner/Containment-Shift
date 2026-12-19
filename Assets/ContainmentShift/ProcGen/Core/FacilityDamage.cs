using System;
using System.Collections.Generic;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    public enum DamageResult { Applied, StaleRevision, UnknownComponent, Unchanged, CannotRepair }

    public readonly struct FacilityPassage
    {
        public FacilityPassage(Connection connection, int floor)
        {
            A = Math.Min(connection.A, connection.B);
            B = Math.Max(connection.A, connection.B);
            Kind = connection.Kind;
            Floor = floor;
            AlongZ = connection.AlongZ;
            Line = connection.Line;
            Start = connection.Start;
            Width = connection.Width;
            string axis = AlongZ ? "z" : "x";
            Id = Kind == ConnectionKind.Stair
                ? FormattableString.Invariant($"stair/{A}/{B}")
                : FormattableString.Invariant($"door/{Floor}/{A}/{B}/{axis}/{Line}/{Start}");
        }

        public string Id { get; }
        public int A { get; }
        public int B { get; }
        public ConnectionKind Kind { get; }
        public int Floor { get; }
        public bool AlongZ { get; }
        public int Line { get; }
        public int Start { get; }
        public int Width { get; }
    }

    public sealed class FacilityDamagePlan
    {
        public const int Schema = 1;

        private FacilityDamagePlan(FacilityLayout layout, FacilityPassage[] passages, FacilityPassage gate,
            FacilityPassage[] servicePath, PlacedItem serviceSource)
        {
            ManifestHash = Manifest.Hash(Manifest.Serialize(layout));
            Entry = layout.Entry;
            Extraction = layout.Extraction;
            RoomCount = layout.Rooms.Count;
            Passages = Array.AsReadOnly(passages);
            Gate = gate;
            ServicePath = Array.AsReadOnly(servicePath);
            int room = serviceSource.Room, x = serviceSource.X, z = serviceSource.Z;
            ServiceId = FormattableString.Invariant($"ventilation/{room}/{x}/{z}/duct");
        }

        public ulong ManifestHash { get; }
        public int Entry { get; }
        public int Extraction { get; }
        public int RoomCount { get; }
        public IReadOnlyList<FacilityPassage> Passages { get; }
        public FacilityPassage Gate { get; }
        public IReadOnlyList<FacilityPassage> ServicePath { get; }
        public string ServiceId { get; }

        /// <summary>Creates a demolition scenario over a validated layout with a fan and an optional door.</summary>
        public static FacilityDamagePlan TryCreate(FacilityLayout layout, string serviceSourceId)
        {
            var passages = layout.Connections.Where(connection => connection.IsTraversable)
                .Select(connection => new FacilityPassage(connection,
                    Math.Min(layout.Rooms[connection.A].Floor, layout.Rooms[connection.B].Floor)))
                .OrderBy(passage => passage.Id, StringComparer.Ordinal).ToArray();
            var source = layout.Items.Where(item => item.Kind == ItemKind.Equipment && item.DefId == serviceSourceId &&
                    item.Room != layout.Extraction)
                .OrderBy(item => item.Room).ThenBy(item => item.Z).ThenBy(item => item.X).FirstOrDefault();
            if (source == null) return null;

            foreach (FacilityPassage gate in passages)
            {
                if (gate.Kind != ConnectionKind.Door) continue;
                var paths = Trace(layout.Rooms.Count, passages, layout.Entry, gate.Id);
                if (paths.visited.Any(reachable => !reachable)) continue;
                var route = Trace(layout.Rooms.Count, passages, source.Room, gate.Id);
                var path = new List<FacilityPassage>();
                for (int room = layout.Extraction; room != source.Room;)
                {
                    FacilityPassage crossing = route.parents[room];
                    path.Add(crossing);
                    room = crossing.A == room ? crossing.B : crossing.A;
                }
                path.Reverse();
                return new FacilityDamagePlan(layout, passages, gate, path.ToArray(), source);
            }
            return null;
        }

        internal static (bool[] visited, FacilityPassage[] parents) Trace(int roomCount, IReadOnlyList<FacilityPassage> passages,
            int origin, string blockedPassage)
        {
            var adjacent = new List<FacilityPassage>[roomCount];
            for (int i = 0; i < adjacent.Length; i++) adjacent[i] = new List<FacilityPassage>();
            foreach (FacilityPassage passage in passages)
            {
                if (passage.Id == blockedPassage) continue;
                adjacent[passage.A].Add(passage);
                adjacent[passage.B].Add(passage);
            }

            var visited = new bool[roomCount];
            var parents = new FacilityPassage[roomCount];
            var pending = new Queue<int>();
            visited[origin] = true;
            pending.Enqueue(origin);
            while (pending.Count != 0)
            {
                int room = pending.Dequeue();
                foreach (FacilityPassage passage in adjacent[room])
                {
                    int next = passage.A == room ? passage.B : passage.A;
                    if (visited[next]) continue;
                    visited[next] = true;
                    parents[next] = passage;
                    pending.Enqueue(next);
                }
            }
            return (visited, parents);
        }
    }

    public readonly struct FacilityDamageSnapshot
    {
        internal FacilityDamageSnapshot(FacilityDamagePlan plan, long revision, bool gateBroken, bool ductBroken)
        {
            ManifestHash = plan.ManifestHash;
            GateId = plan.Gate.Id;
            DuctId = plan.ServiceId;
            Revision = revision;
            GateBroken = gateBroken;
            DuctBroken = ductBroken;
        }

        public int Schema => FacilityDamagePlan.Schema;
        public ulong ManifestHash { get; }
        public long Revision { get; }
        public string GateId { get; }
        public string DuctId { get; }
        public bool GateBroken { get; }
        public bool DuctBroken { get; }
        public bool VentilationAvailable => !DuctBroken;
    }

    /// <summary>Host-owned damage state. The caller checks interaction authorization before applying commands.</summary>
    public sealed class FacilityDamage
    {
        private readonly FacilityDamagePlan plan;
        private long revision;
        private bool gateBroken, ductBroken;

        public FacilityDamage(FacilityDamagePlan plan) =>
            this.plan = plan ?? throw new ArgumentNullException(nameof(plan));

        public FacilityDamageSnapshot Snapshot => new FacilityDamageSnapshot(plan, revision, gateBroken, ductBroken);

        public bool IsOpen(FacilityPassage passage) => passage.Id != plan.Gate.Id || gateBroken;

        public bool[] ReachableRooms() =>
            FacilityDamagePlan.Trace(plan.RoomCount, plan.Passages, plan.Entry, gateBroken ? null : plan.Gate.Id).visited;

        public DamageResult SetBroken(long expectedRevision, string componentId, bool broken)
        {
            if (expectedRevision != revision) return DamageResult.StaleRevision;
            if (componentId == plan.Gate.Id)
            {
                if (gateBroken == broken) return DamageResult.Unchanged;
                if (!broken) return DamageResult.CannotRepair;
                gateBroken = true;
            }
            else if (componentId == plan.ServiceId)
            {
                if (ductBroken == broken) return DamageResult.Unchanged;
                ductBroken = broken;
            }
            else return DamageResult.UnknownComponent;

            revision++;
            return DamageResult.Applied;
        }
    }
}
