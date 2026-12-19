using System;

namespace ContainmentShift.ProcGen
{
    public enum ServiceMountIssue { None, NeedsRiser, ReservedGeometry, InsufficientHeadroom }

    public readonly struct ServiceMount
    {
        internal ServiceMount(FacilityPassage passage, int bottomDm, int heightDm)
        {
            PassageId = passage.Id;
            Floor = passage.Floor;
            double center = passage.Start + passage.Width * 0.5;
            X = passage.AlongZ ? passage.Line : center;
            Z = passage.AlongZ ? center : passage.Line;
            BottomDm = bottomDm;
            HeightDm = heightDm;
        }

        public string PassageId { get; }
        public int Floor { get; }
        public double X { get; }
        public double Z { get; }
        public int BottomDm { get; }
        public int HeightDm { get; }
    }

    public static class ServiceMounts
    {
        // Use the existing 2.2 m opening and reserve 0.1 m for the door frame above it.
        public const int OpeningHeightDm = 22;
        public const int FrameMarginDm = 1;
        public const int SlabMarginDm = 2;

        /// <summary>Checks a wall penetration envelope. Mount approval says nothing about the run between walls.</summary>
        public static ServiceMountIssue TryPlanAboveDoor(FacilityLayout layout, FacilityPassage passage,
            int envelopeDm, out ServiceMount mount)
        {
            if (envelopeDm < 1) throw new ArgumentOutOfRangeException(nameof(envelopeDm));
            mount = default;
            if (passage.Kind == ConnectionKind.Stair) return ServiceMountIssue.NeedsRiser;
            var a = layout.Rooms[passage.A];
            var b = layout.Rooms[passage.B];
            if (passage.Kind != ConnectionKind.Door || a.Role == RoomRole.Stair || b.Role == RoomRole.Stair ||
                a.PlatformSide >= 0 || b.PlatformSide >= 0)
                return ServiceMountIssue.ReservedGeometry;

            int bottom = OpeningHeightDm + FrameMarginDm;
            int headroom = Math.Min(Math.Min(a.CeilingDm, b.CeilingDm), layout.FloorHeightM * 10 - SlabMarginDm);
            if (envelopeDm > passage.Width * 10 || envelopeDm > headroom - bottom)
                return ServiceMountIssue.InsufficientHeadroom;

            int centerInHalfDm = passage.Start * 20 + passage.Width * 10;
            int firstCell = (int)Math.Floor((centerInHalfDm - envelopeDm) / 20.0);
            int endCell = (int)Math.Ceiling((centerInHalfDm + envelopeDm) / 20.0);
            for (int cell = firstCell; cell < endCell; cell++)
                if (!BoundaryCellFree(a, passage, cell) || !BoundaryCellFree(b, passage, cell))
                    return ServiceMountIssue.ReservedGeometry;

            mount = new ServiceMount(passage, bottom, envelopeDm);
            return ServiceMountIssue.None;
        }

        private static bool BoundaryCellFree(Room room, FacilityPassage passage, int offset)
        {
            int x = passage.AlongZ ? (passage.Line == room.Rect.X ? 0 : room.Rect.W - 1) : offset - room.Rect.X;
            int z = passage.AlongZ ? offset - room.Rect.Z : (passage.Line == room.Rect.Z ? 0 : room.Rect.D - 1);
            return room.CellAt(x, z) == Cell.Free;
        }
    }
}
