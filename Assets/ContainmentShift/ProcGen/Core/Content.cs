using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace ContainmentShift.ProcGen
{
    /// <summary>What a room can be used for. A room archetype may allow several roles.</summary>
    [Flags]
    public enum RoomRole
    {
        None = 0,
        Entry = 1,
        Extraction = 2,
        Objective = 4,     // may host a mission objective
        Landmark = 8,      // recognisable orientation anchor (pump hall, control room)
        Corridor = 16,
        Stair = 32,
        Filler = 64,       // may be used for ordinary branch and spine rooms
    }

    /// <summary>A piece of equipment a room may contain. All sizes are whole metres (grid cells).</summary>
    public sealed class EquipmentDef
    {
        public string Id;
        public int W = 1, D = 1;
        public bool AgainstWall = true;
        public double Chance = 1.0;          // chance the item type appears at all in a room
        public int MinCount = 1, MaxCount = 1;
        public bool ObjectiveCandidate;      // a mission objective can be attached to this item
    }

    /// <summary>
    /// A data-driven room type. Generators only read these fields; adding a new archetype to a catalog adds it
    /// to every facility archetype whose weights mention it, with no generator change.
    /// </summary>
    public sealed class RoomArchetype
    {
        public string Id;
        public RoomRole Roles = RoomRole.Filler;
        public int MinW = 4, MaxW = 8, MinD = 4, MaxD = 8;     // metres
        public int MinCeilingDm = 30, MaxCeilingDm = 36;      // decimetres (integers keep manifests exact)
        public double ColumnChance, PartitionChance, PlatformChance;
        public double LootPerRoom = 0.5;
        public string[] Tags = Array.Empty<string>();         // infrastructure present: water, power, gas, steam, chemical, ...
        public EquipmentDef[] Equipment = Array.Empty<EquipmentDef>();
        public int MaxPerFacility = int.MaxValue;
    }

    /// <summary>A hazard may only appear where its source exists (design rule: no gas leak without a gas installation).</summary>
    public sealed class HazardDef
    {
        public string Id;
        public string[] RequiresAnyTag = Array.Empty<string>();
        public double Weight = 1;
    }

    public sealed class LootDef
    {
        public string Id;
        public double Weight = 1;
        public int MinValue = 10, MaxValue = 50;
    }

    public sealed class EnemyDef
    {
        public string Id;
        public double Weight = 1;
        public int MinEntrySteps = 3;   // never spawn closer than this many rooms to the entry
    }

    /// <summary>One facility type: how big, how branchy, which rooms, which floors direction.</summary>
    public sealed class FacilityArchetype
    {
        public string Id;
        public int MinFloors = 1, MaxFloors = 2;
        public int FloorDirection = 1;              // +1 builds upward, -1 builds underground
        public int FloorHeightM = 5;
        public int MinSpine = 3, MaxSpine = 6;      // main-route rooms per floor
        public double BranchChance = 0.5;
        public int MaxBranchDepth = 2;
        public double LoopChance = 0.35;            // chance to open a door between two adjacent unconnected rooms
        public double Compactness = 0.5;            // chance a room is placed where it touches the most neighbours (more loops, denser plans)
        public int MinObjectives = 1, MaxObjectives = 3;
        public int MinLandmarks = 1;
        public int MaxExtentM = 96;                 // footprint bound per floor (square, centred on the entry)
        public double HazardDensity = 0.15;
        public int MinEnemies = 0, MaxEnemies = 2;
        public string EntryArchetype = "entry_lobby";
        public string ExtractionArchetype = "extraction_bay";
        public string StairArchetype = "stairwell";
        public string CorridorArchetype = "corridor";
        public string[] WeightKeys = Array.Empty<string>();   // parallel arrays keep the definition serialisable
        public double[] Weights = Array.Empty<double>();

        public double WeightOf(string archetypeId)
        {
            for (int i = 0; i < WeightKeys.Length; i++) if (WeightKeys[i] == archetypeId) return Weights[i];
            return 0;
        }
    }

    /// <summary>All content the generators may use. Versioned and hashed so a layout records exactly what it was built from.</summary>
    public sealed class ContentCatalog
    {
        public string Version = "content-0.1.0";
        public List<RoomArchetype> Rooms = new List<RoomArchetype>();
        public List<FacilityArchetype> Facilities = new List<FacilityArchetype>();
        public List<HazardDef> Hazards = new List<HazardDef>();
        public List<LootDef> Loot = new List<LootDef>();
        public List<EnemyDef> Enemies = new List<EnemyDef>();

        private Dictionary<string, RoomArchetype> roomIndex;

        public RoomArchetype Room(string id)
        {
            if (roomIndex == null || roomIndex.Count != Rooms.Count)
            {
                roomIndex = new Dictionary<string, RoomArchetype>(StringComparer.Ordinal);
                foreach (RoomArchetype r in Rooms) roomIndex[r.Id] = r;
            }
            return id != null && roomIndex.TryGetValue(id, out RoomArchetype a) ? a : null;
        }

        public FacilityArchetype Facility(string id)
        {
            foreach (FacilityArchetype f in Facilities) if (f.Id == id) return f;
            return null;
        }

        /// <summary>Order-sensitive canonical description. Its hash identifies the catalog in every manifest.</summary>
        public string Canonical()
        {
            var sb = new StringBuilder();
            sb.Append("catalog ").Append(Version).Append('\n');
            foreach (RoomArchetype r in Rooms)
            {
                sb.Append("room ").Append(r.Id).Append(' ').Append((int)r.Roles).Append(' ')
                  .Append(r.MinW).Append(' ').Append(r.MaxW).Append(' ').Append(r.MinD).Append(' ').Append(r.MaxD).Append(' ')
                  .Append(r.MinCeilingDm).Append(' ').Append(r.MaxCeilingDm).Append(' ')
                  .Append(F(r.ColumnChance)).Append(' ').Append(F(r.PartitionChance)).Append(' ').Append(F(r.PlatformChance)).Append(' ')
                  .Append(F(r.LootPerRoom)).Append(' ').Append(r.MaxPerFacility).Append(' ').Append(string.Join(",", r.Tags)).Append('\n');
                foreach (EquipmentDef e in r.Equipment)
                    sb.Append(" eq ").Append(e.Id).Append(' ').Append(e.W).Append(' ').Append(e.D).Append(' ').Append(e.AgainstWall ? 1 : 0)
                      .Append(' ').Append(F(e.Chance)).Append(' ').Append(e.MinCount).Append(' ').Append(e.MaxCount).Append(' ')
                      .Append(e.ObjectiveCandidate ? 1 : 0).Append('\n');
            }
            foreach (FacilityArchetype f in Facilities)
            {
                sb.Append("facility ").Append(f.Id).Append(' ').Append(f.MinFloors).Append(' ').Append(f.MaxFloors).Append(' ')
                  .Append(f.FloorDirection).Append(' ').Append(f.FloorHeightM).Append(' ').Append(f.MinSpine).Append(' ').Append(f.MaxSpine).Append(' ')
                  .Append(F(f.BranchChance)).Append(' ').Append(f.MaxBranchDepth).Append(' ').Append(F(f.LoopChance)).Append(' ').Append(F(f.Compactness)).Append(' ')
                  .Append(f.MinObjectives).Append(' ').Append(f.MaxObjectives).Append(' ').Append(f.MinLandmarks).Append(' ')
                  .Append(f.MaxExtentM).Append(' ').Append(F(f.HazardDensity)).Append(' ').Append(f.MinEnemies).Append(' ').Append(f.MaxEnemies).Append(' ')
                  .Append(f.EntryArchetype).Append(' ').Append(f.ExtractionArchetype).Append(' ').Append(f.StairArchetype).Append(' ').Append(f.CorridorArchetype).Append('\n');
                for (int i = 0; i < f.WeightKeys.Length; i++) sb.Append(" w ").Append(f.WeightKeys[i]).Append(' ').Append(F(f.Weights[i])).Append('\n');
            }
            foreach (HazardDef h in Hazards) sb.Append("hazard ").Append(h.Id).Append(' ').Append(F(h.Weight)).Append(' ').Append(string.Join(",", h.RequiresAnyTag)).Append('\n');
            foreach (LootDef l in Loot) sb.Append("loot ").Append(l.Id).Append(' ').Append(F(l.Weight)).Append(' ').Append(l.MinValue).Append(' ').Append(l.MaxValue).Append('\n');
            foreach (EnemyDef e in Enemies) sb.Append("enemy ").Append(e.Id).Append(' ').Append(F(e.Weight)).Append(' ').Append(e.MinEntrySteps).Append('\n');
            return sb.ToString();
        }

        public ulong Hash() => Seeds.Fnv1a64(Canonical());

        private static string F(double v) => v.ToString("R", CultureInfo.InvariantCulture);

        /// <summary>Static checks a content author gets before any generation runs.</summary>
        public List<string> Validate()
        {
            var errors = new List<string>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (RoomArchetype r in Rooms)
            {
                if (string.IsNullOrEmpty(r.Id) || r.Id.IndexOf(' ') >= 0) errors.Add("room id empty or has a space: '" + r.Id + "'");
                if (!seen.Add(r.Id)) errors.Add("duplicate room id " + r.Id);
                if (r.MinW < 2 || r.MinD < 2 || r.MaxW < r.MinW || r.MaxD < r.MinD) errors.Add("room " + r.Id + " has invalid size range");
                if (r.MinCeilingDm < 22 || r.MaxCeilingDm < r.MinCeilingDm) errors.Add("room " + r.Id + " has invalid ceiling range");
                foreach (EquipmentDef e in r.Equipment)
                    if (e.W < 1 || e.D < 1 || e.MinCount < 0 || e.MaxCount < e.MinCount || string.IsNullOrEmpty(e.Id))
                        errors.Add("room " + r.Id + " equipment " + e.Id + " invalid");
            }
            foreach (FacilityArchetype f in Facilities)
            {
                if (f.WeightKeys.Length != f.Weights.Length) errors.Add("facility " + f.Id + " weight arrays differ in length");
                foreach (string k in f.WeightKeys) if (Room(k) == null) errors.Add("facility " + f.Id + " weights unknown room " + k);
                Check(errors, f, f.EntryArchetype, RoomRole.Entry);
                Check(errors, f, f.ExtractionArchetype, RoomRole.Extraction);
                Check(errors, f, f.StairArchetype, RoomRole.Stair);
                Check(errors, f, f.CorridorArchetype, RoomRole.Corridor);
                if (f.MinFloors < 1 || f.MaxFloors < f.MinFloors) errors.Add("facility " + f.Id + " invalid floors");
                if (f.MinSpine < 1 || f.MaxSpine < f.MinSpine) errors.Add("facility " + f.Id + " invalid spine");
                if (f.FloorDirection != 1 && f.FloorDirection != -1) errors.Add("facility " + f.Id + " FloorDirection must be 1 or -1");
                bool anyObjective = false, anyLandmark = false;
                for (int i = 0; i < f.WeightKeys.Length; i++)
                {
                    RoomArchetype a = Room(f.WeightKeys[i]);
                    if (a == null || f.Weights[i] <= 0) continue;
                    anyObjective |= (a.Roles & RoomRole.Objective) != 0;
                    anyLandmark |= (a.Roles & RoomRole.Landmark) != 0;
                }
                if (f.MaxObjectives > 0 && !anyObjective) errors.Add("facility " + f.Id + " has no weighted objective-capable room");
                if (f.MinLandmarks > 0 && !anyLandmark) errors.Add("facility " + f.Id + " has no weighted landmark room");
            }
            return errors;
        }

        private void Check(List<string> errors, FacilityArchetype f, string id, RoomRole role)
        {
            RoomArchetype a = Room(id);
            if (a == null) errors.Add("facility " + f.Id + " references missing room " + id);
            else if ((a.Roles & role) == 0) errors.Add("facility " + f.Id + " room " + id + " lacks role " + role);
        }
    }
}
