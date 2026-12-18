using System.Collections.Generic;

namespace ContainmentShift.ProcGen
{
    /// <summary>Axis-aligned rectangle on one floor, in whole metres. X/Z is the minimum corner.</summary>
    public struct GridRect
    {
        public int X, Z, W, D;
        public GridRect(int x, int z, int w, int d) { X = x; Z = z; W = w; D = d; }
        public int MaxX => X + W;
        public int MaxZ => Z + D;
        public int Area => W * D;

        /// <summary>True when the interiors intersect. Rectangles that only touch along an edge do not overlap.</summary>
        public bool Overlaps(GridRect o) => X < o.MaxX && o.X < MaxX && Z < o.MaxZ && o.Z < MaxZ;
        public bool Equals(GridRect o) => X == o.X && Z == o.Z && W == o.W && D == o.D;
        public override string ToString() => X + "," + Z + " " + W + "x" + D;
    }

    public enum ConnectionKind { Door = 0, Stair = 1, Window = 2 }

    /// <summary>
    /// A connection between two rooms. Doors and windows sit on a shared wall: <see cref="AlongZ"/> true means the
    /// wall runs along Z at x = <see cref="Line"/>, and the opening spans z in [Start, Start + Width). Stair links
    /// join two stairwells on adjacent floors and have no wall.
    /// </summary>
    public sealed class Connection
    {
        public int A, B;
        public ConnectionKind Kind;
        public bool AlongZ;
        public int Line, Start, Width;
        public bool IsTraversable => Kind != ConnectionKind.Window;
    }

    public enum ItemKind { Equipment = 0, Objective = 1, Loot = 2, Hazard = 3, EnemySpawn = 4 }

    /// <summary>Anything placed inside a room. Coordinates are local cells of that room; Access is the free cell a player stands on to use it.</summary>
    public sealed class PlacedItem
    {
        public ItemKind Kind;
        public string DefId;
        public int Room;
        public int X, Z, W = 1, D = 1;
        public int AccessX, AccessZ;
        public int Value;          // loot value, enemy count, etc.
        public int Parent = -1;    // objective attached to equipment item index
    }

    /// <summary>Cell codes in a room's interior grid.</summary>
    public static class Cell
    {
        public const byte Free = 0, Column = 1, Partition = 2, Equipment = 3;
        public static bool Blocks(byte c) => c != Free;
    }

    public sealed class Room
    {
        public int Id;
        public int Floor;                  // index in build order; elevation = Floor * FloorDirection * FloorHeight
        public string Archetype;
        public RoomRole Role;              // the role this room actually plays (Entry, Extraction, Stair, Corridor, Objective, Landmark or Filler)
        public GridRect Rect;
        public int CeilingDm;
        public int StairPartner = -1;
        public int TreeDepth;              // rooms from the entry along the generation tree
        public int PlatformSide = -1;      // -1 none, 0 +X wall, 1 -X, 2 +Z, 3 -Z (elevated walkway, metadata only)
        public byte[] Cells;               // Rect.W * Rect.D, row-major by z then x
        public byte CellAt(int x, int z) => Cells[z * Rect.W + x];
    }

    /// <summary>A complete generated facility. The host's manifest of this object is authoritative.</summary>
    public sealed class FacilityLayout
    {
        public string GeneratorVersion;
        public string CatalogVersion;
        public ulong CatalogHash;
        public string Archetype;
        public ulong FacilitySeed;
        public int Attempt;
        public bool Fallback;
        public int FloorCount;
        public int FloorDirection;
        public int FloorHeightM;
        public int Entry = -1, Extraction = -1;
        public List<int> ObjectiveRooms = new List<int>();
        public List<Room> Rooms = new List<Room>();
        public List<Connection> Connections = new List<Connection>();
        public List<PlacedItem> Items = new List<PlacedItem>();
        public SortedDictionary<string, string> Environment = new SortedDictionary<string, string>(System.StringComparer.Ordinal);
        public int PrunedRooms;            // optional rooms dropped because they could not be embedded
        public int CorridorsInserted;
    }
}
