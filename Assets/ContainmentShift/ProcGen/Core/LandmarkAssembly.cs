using System;
using System.Collections.Generic;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    /// <summary>One occupied metre cube relative to a room floor.</summary>
    public readonly struct LandmarkVoxel
    {
        public LandmarkVoxel(int x, int y, int z) { X = x; Y = y; Z = z; }
        public int X { get; }
        public int Y { get; }
        public int Z { get; }
    }

    public static class LandmarkAssembly
    {
        /// <summary>Both backends apply the same room bounds and compare the same two authored modules.</summary>
        public static bool Fits(int width, int height, int depth, IReadOnlyList<LandmarkVoxel> first,
            IReadOnlyList<LandmarkVoxel> second, bool useVoxelOccupancy)
        {
            if (first.Count == 0 || second.Count == 0)
                return false;
            if (!Within(first, width, height, depth) || !Within(second, width, height, depth))
                return false;
            if (!useVoxelOccupancy)
            {
                var a = Bounds(first);
                var b = Bounds(second);
                return !a.footprint.Overlaps(b.footprint) || a.top < b.bottom || b.top < a.bottom;
            }

            var occupied = new HashSet<(int, int, int)>();
            foreach (LandmarkVoxel cell in first)
                occupied.Add((cell.X, cell.Y, cell.Z));
            return !second.Any(cell => occupied.Contains((cell.X, cell.Y, cell.Z)));
        }

        private static bool Within(IReadOnlyList<LandmarkVoxel> cells, int w, int h, int d) =>
            cells.All(cell => cell.X >= 0 && cell.X < w && cell.Y >= 0 && cell.Y < h && cell.Z >= 0 && cell.Z < d);

        private static (GridRect footprint, int bottom, int top) Bounds(IReadOnlyList<LandmarkVoxel> cells)
        {
            LandmarkVoxel first = cells[0];
            int minX = first.X, maxX = first.X, minZ = first.Z, maxZ = first.Z, minY = first.Y, maxY = first.Y;
            foreach (LandmarkVoxel cell in cells)
            {
                minX = Math.Min(minX, cell.X); maxX = Math.Max(maxX, cell.X);
                minY = Math.Min(minY, cell.Y); maxY = Math.Max(maxY, cell.Y);
                minZ = Math.Min(minZ, cell.Z); maxZ = Math.Max(maxZ, cell.Z);
            }
            return (new GridRect(minX, minZ, maxX - minX + 1, maxZ - minZ + 1), minY, maxY);
        }

        /// <summary>Authored overhead drill gantry and vent plenum, rotated by a separate content seed.</summary>
        public static (LandmarkVoxel[] gantry, LandmarkVoxel[] plenum) DrillChamber(Room room, ulong facilitySeed)
        {
            ulong seed = Seeds.Derive(facilitySeed, "architecture/drill-gantry-v1", (ulong)room.Id);
            int quarterTurns = (int)(seed % 4);
            int span = 5 + (int)(seed / 4 % 2);
            var gantry = new List<LandmarkVoxel>();
            var plenum = new List<LandmarkVoxel>();
            for (int z = 0; z < span; z++)
            for (int x = 0; x < span; x++)
            {
                bool frame = x == 0 || z == 0;
                bool machinery = x >= 2 && z >= 2 && x < span - 1 && z < span - 1;
                if (!frame && !machinery) continue;
                int rx = x, rz = z;
                for (int turn = 0; turn < quarterTurns; turn++)
                    (rx, rz) = (span - 1 - rz, rx);
                var cell = new LandmarkVoxel(rx + (room.Rect.W - span) / 2, 4, rz + (room.Rect.D - span) / 2);
                (frame ? gantry : plenum).Add(cell);
            }
            return (gantry.ToArray(), plenum.ToArray());
        }
    }
}
