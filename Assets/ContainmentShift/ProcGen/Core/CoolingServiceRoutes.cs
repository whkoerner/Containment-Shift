using System;
using System.Collections.Generic;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    public enum CoolingServiceRouteIssue { None, InvalidLayout, MissingRoom, NoServicePath }

    /// <summary>A structural crossing candidate for a service. Door coordinates describe the wall opening.</summary>
    public readonly struct ServiceCrossing
    {
        internal ServiceCrossing(int fromRoom, int toRoom, Connection connection)
        {
            FromRoom = fromRoom;
            ToRoom = toRoom;
            Kind = connection.Kind;
            AlongZ = connection.AlongZ;
            Line = connection.Line;
            Start = connection.Start;
            Width = connection.Width;
        }

        public int FromRoom { get; }
        public int ToRoom { get; }
        public ConnectionKind Kind { get; }
        public bool AlongZ { get; }
        public int Line { get; }
        public int Start { get; }
        public int Width { get; }
        internal (int, int) RoomPair => (Math.Min(FromRoom, ToRoom), Math.Max(FromRoom, ToRoom));
    }

    public sealed class CoolingServiceRoute
    {
        internal CoolingServiceRoute(CoolingLink link, CoolingNode from, CoolingNode to,
            ServiceCrossing[] primary, ServiceCrossing[] alternate)
        {
            Link = link;
            From = from;
            To = to;
            Primary = Array.AsReadOnly(primary);
            Alternate = Array.AsReadOnly(alternate);
        }

        public CoolingLink Link { get; }
        public CoolingNode From { get; }
        public CoolingNode To { get; }
        public IReadOnlyList<ServiceCrossing> Primary { get; }
        public IReadOnlyList<ServiceCrossing> Alternate { get; }
    }

    /// <summary>Projects the existing coolant graph onto room crossings for planning and offline validation.</summary>
    public static class CoolingServiceRoutes
    {
        public const int Version = 1;

        public static CoolingServiceRouteIssue TryPlan(FacilityLayout layout, CoolingGraph graph,
            out IReadOnlyList<CoolingServiceRoute> routes)
        {
            routes = Array.Empty<CoolingServiceRoute>();
            if (graph == null) throw new ArgumentNullException(nameof(graph));
            if (layout == null || layout.Rooms.Count == 0 || layout.Rooms.Count > CoolingMissionPlanner.MaxRooms ||
                layout.Connections.Count > CoolingMissionPlanner.MaxConnections)
                return CoolingServiceRouteIssue.InvalidLayout;

            var adjacency = new Dictionary<int, List<ServiceCrossing>>();
            foreach (Room room in layout.Rooms)
                if (room == null || room.Id < 0 || !adjacency.TryAdd(room.Id, new List<ServiceCrossing>()))
                    return CoolingServiceRouteIssue.InvalidLayout;

            foreach (Connection connection in layout.Connections)
            {
                if (connection == null || connection.A == connection.B ||
                    !adjacency.TryGetValue(connection.A, out var a) ||
                    !adjacency.TryGetValue(connection.B, out var b))
                    return CoolingServiceRouteIssue.InvalidLayout;
                switch (connection.Kind)
                {
                    case ConnectionKind.Window:
                        continue;
                    case ConnectionKind.Door:
                    case ConnectionKind.Stair:
                        a.Add(new ServiceCrossing(connection.A, connection.B, connection));
                        b.Add(new ServiceCrossing(connection.B, connection.A, connection));
                        break;
                    default:
                        return CoolingServiceRouteIssue.InvalidLayout;
                }
            }

            // Sort on the structural fields so reordering the manifest records cannot change a tie.
            var ordered = adjacency.ToDictionary(pair => pair.Key, pair => pair.Value.OrderBy(c => c.ToRoom)
                .ThenBy(c => c.Kind).ThenBy(c => c.AlongZ).ThenBy(c => c.Line).ThenBy(c => c.Start)
                .ThenBy(c => c.Width).ToArray());
            if (graph.Nodes.Values.Any(node => !ordered.ContainsKey(node.Room)))
                return CoolingServiceRouteIssue.MissingRoom;

            var planned = new List<CoolingServiceRoute>();
            foreach (CoolingLink link in graph.Links)
            {
                CoolingNode from = graph.Nodes[link.From];
                CoolingNode to = graph.Nodes[link.To];
                var primary = FindPath(ordered, from.Room, to.Room, null);
                if (primary == null) return CoolingServiceRouteIssue.NoServicePath;

                var alternate = Array.Empty<ServiceCrossing>();
                if (link.Kind == CoolingLinkKind.Power && primary.Length > 0)
                {
                    var excluded = new HashSet<(int, int)>(primary.Select(c => c.RoomPair));
                    alternate = FindPath(ordered, from.Room, to.Room, excluded) ?? alternate;
                }
                planned.Add(new CoolingServiceRoute(link, from, to, primary, alternate));
            }
            routes = planned.AsReadOnly();
            return CoolingServiceRouteIssue.None;
        }

        private static ServiceCrossing[] FindPath(Dictionary<int, ServiceCrossing[]> adjacency,
            int from, int to, HashSet<(int, int)> excluded)
        {
            if (from == to) return Array.Empty<ServiceCrossing>();

            var previous = new Dictionary<int, ServiceCrossing>();
            var visit = new Queue<int>();
            visit.Enqueue(from);
            while (visit.Count > 0)
            {
                foreach (ServiceCrossing crossing in adjacency[visit.Dequeue()])
                {
                    int next = crossing.ToRoom;
                    if (next == from || (excluded != null && excluded.Contains(crossing.RoomPair)) ||
                        !previous.TryAdd(next, crossing))
                        continue;
                    if (next == to)
                    {
                        var path = new List<ServiceCrossing>();
                        for (int room = to; room != from; room = previous[room].FromRoom)
                            path.Add(previous[room]);
                        path.Reverse();
                        return path.ToArray();
                    }
                    visit.Enqueue(next);
                }
            }
            return null;
        }
    }
}
