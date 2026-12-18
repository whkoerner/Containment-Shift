using System;
using System.Collections.Generic;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    public readonly struct FacilityDynamicSocket
    {
        internal FacilityDynamicSocket(string id, int room, int floor, float x, float z, bool alongZ, int width)
        {
            Id = id;
            Room = room;
            Floor = floor;
            X = x;
            Z = z;
            AlongZ = alongZ;
            Width = width;
        }

        public string Id { get; }
        public int Room { get; }
        public int Floor { get; }
        public float X { get; }
        public float Z { get; }
        public bool AlongZ { get; }
        public int Width { get; }
    }

    /// <summary>Plans host-owned dynamic sockets from an already validated manifest. No objects are created here.</summary>
    public static class FacilityDynamicSockets
    {
        public static IReadOnlyList<FacilityDynamicSocket> Doors(FacilityLayout layout)
        {
            if (layout == null) throw new ArgumentNullException(nameof(layout));
            var sockets = new List<FacilityDynamicSocket>();
            foreach (Connection door in layout.Connections)
            {
                if (door.Kind != ConnectionKind.Door) continue;
                int first = Math.Min(door.A, door.B), second = Math.Max(door.A, door.B);
                Room room = layout.Rooms[first];
                string axis = door.AlongZ ? "z" : "x";
                string id = FormattableString.Invariant($"door/{room.Floor}/{first}/{second}/{axis}/{door.Line}/{door.Start}");
                float midpoint = door.Start + door.Width * 0.5f;
                sockets.Add(new FacilityDynamicSocket(id, first, room.Floor,
                    door.AlongZ ? door.Line : midpoint, door.AlongZ ? midpoint : door.Line, door.AlongZ, door.Width));
            }
            return Array.AsReadOnly(sockets.OrderBy(s => s.Id, StringComparer.Ordinal).ToArray());
        }

        public static IReadOnlyList<FacilityDynamicSocket> Props(FacilityLayout layout, int limit)
        {
            if (layout == null) throw new ArgumentNullException(nameof(layout));
            if (limit < 0 || limit > 4) throw new ArgumentOutOfRangeException(nameof(limit));
            var sockets = new List<FacilityDynamicSocket>(limit);
            foreach (Room room in layout.Rooms.OrderBy(r => r.Id))
            {
                if (sockets.Count == limit) break;
                if (room.Role == RoomRole.Entry || room.Role == RoomRole.Extraction ||
                    room.Role == RoomRole.Stair || room.Role == RoomRole.Corridor)
                    continue;
                var protectedCells = new HashSet<int>();
                var anchors = new List<int>();
                FacilityGenerator.DoorCells(layout, room, anchors, protectedCells);
                foreach (PlacedItem item in layout.Items)
                    if (item.Room == room.Id && item.Kind != ItemKind.Hazard)
                    {
                        int cell = item.AccessZ * room.Rect.W + item.AccessX;
                        anchors.Add(cell);
                        protectedCells.Add(cell);
                    }

                var occupancy = (byte[])room.Cells.Clone();
                for (int z = 1; z < room.Rect.D - 1; z++)
                {
                    int before = sockets.Count;
                    for (int x = 1; x < room.Rect.W - 1; x++)
                    {
                        int cell = z * room.Rect.W + x;
                        if (protectedCells.Contains(cell) || occupancy[cell] != Cell.Free) continue;
                        occupancy[cell] = Cell.Equipment;
                        bool connected = FacilityGenerator.AnchorsConnected(occupancy, room.Rect.W, room.Rect.D, anchors);
                        occupancy[cell] = Cell.Free;
                        if (!connected) continue;
                        string id = FormattableString.Invariant($"prop/{room.Floor}/{room.Id}/{x}/{z}");
                        sockets.Add(new FacilityDynamicSocket(id, room.Id, room.Floor,
                            room.Rect.X + x + 0.5f, room.Rect.Z + z + 0.5f, false, 1));
                        break;
                    }
                    if (sockets.Count != before) break; // One prop per room keeps the reserved paths independent.
                }
            }
            return sockets.AsReadOnly();
        }
    }
}
