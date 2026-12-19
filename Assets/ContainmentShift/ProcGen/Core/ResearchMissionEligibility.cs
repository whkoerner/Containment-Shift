using System;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    public enum ResearchMissionIssue { None, UnsupportedBiome, MissingEquipment, InaccessibleEquipment, BlockedExtraction }

    public readonly struct ResearchDataBinding
    {
        internal ResearchDataBinding(PlacedItem rack, int extraction)
        {
            RackRoom = rack.Room;
            RackId = FormattableString.Invariant($"room/{rack.Room}/cell/{rack.X}/{rack.Z}/research-data");
            AccessX = rack.AccessX;
            AccessZ = rack.AccessZ;
            ExtractionRoom = extraction;
        }
        public int RackRoom { get; }
        public string RackId { get; }
        public int AccessX { get; }
        public int AccessZ { get; }
        public int ExtractionRoom { get; }
    }

    public static class ResearchMissionEligibility
    {
        /// <summary>Eligibility for a proposed local data recovery shift on a validated Research Wing layout.</summary>
        public static ResearchMissionIssue TryBind(FacilityLayout layout, out ResearchDataBinding binding,
            Func<int, bool> reachable = null)
        {
            binding = default;
            if (layout.Archetype != "research_wing") return ResearchMissionIssue.UnsupportedBiome;
            var racks = layout.Items.Where(item => item.Kind == ItemKind.Equipment && item.DefId == "server_rack")
                .OrderBy(item => item.Room).ThenBy(item => item.Z).ThenBy(item => item.X).ToArray();
            if (racks.Length == 0) return ResearchMissionIssue.MissingEquipment;
            if (reachable == null)
            {
                int[] distances = FacilityGenerator.Distances(layout, layout.Entry);
                reachable = room => distances[room] >= 0;
            }
            if (!reachable(layout.Extraction)) return ResearchMissionIssue.BlockedExtraction;
            var rack = racks.FirstOrDefault(item => reachable(item.Room));
            if (rack == null) return ResearchMissionIssue.InaccessibleEquipment;
            binding = new ResearchDataBinding(rack, layout.Extraction);
            return ResearchMissionIssue.None;
        }
    }
}
