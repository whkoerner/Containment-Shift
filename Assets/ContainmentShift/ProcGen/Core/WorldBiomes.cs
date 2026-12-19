using System;
using System.Collections.Generic;
using System.Linq;

namespace ContainmentShift.ProcGen
{
    public sealed class WorldBiome
    {
        private readonly Func<ContentCatalog> createCatalog;

        public WorldBiome(string id, string version, Func<ContentCatalog> createCatalog)
        {
            if (string.IsNullOrWhiteSpace(id) || string.IsNullOrWhiteSpace(version))
                throw new ArgumentException("Biome identity and version are required.");
            Id = id;
            Version = version;
            this.createCatalog = createCatalog ?? throw new ArgumentNullException(nameof(createCatalog));
        }

        public string Id { get; }
        public string Version { get; }

        public ContentCatalog CreateCatalog()
        {
            ContentCatalog catalog = createCatalog();
            if (catalog == null || catalog.Facilities.Count(facility => facility.Id == Id) != 1)
                throw new InvalidOperationException("Biome catalog must define its facility exactly once: " + Id);
            List<string> errors = catalog.Validate();
            if (errors.Count != 0)
                throw new InvalidOperationException(string.Join("; ", errors));
            return catalog;
        }
    }

    public sealed class WorldBiomeRegistry
    {
        private readonly SortedDictionary<string, WorldBiome> biomes =
            new SortedDictionary<string, WorldBiome>(StringComparer.Ordinal);

        public void Register(WorldBiome biome)
        {
            if (biome == null) throw new ArgumentNullException(nameof(biome));
            biomes.Add(biome.Id, biome);
        }

        public WorldBiome Get(string id) => biomes[id];
        public IReadOnlyList<string> Ids => Array.AsReadOnly(biomes.Keys.ToArray());
    }

    public static class ContainmentShiftBiomes
    {
        public const string Excavation = "excavation_experimental";

        public static WorldBiomeRegistry CreateRegistry()
        {
            var registry = new WorldBiomeRegistry();
            foreach (FacilityArchetype facility in DefaultCatalog.Create().Facilities)
                registry.Register(new WorldBiome(facility.Id, "1", DefaultCatalog.Create));
            registry.Register(new WorldBiome(Excavation, "1", CreateExcavation));
            return registry;
        }

        private static ContentCatalog CreateExcavation()
        {
            ContentCatalog catalog = DefaultCatalog.Create();
            catalog.Version = "excavation-experiment-1";
            catalog.Rooms.Add(new RoomArchetype
            {
                Id = "drill_chamber", Roles = RoomRole.Landmark | RoomRole.Objective | RoomRole.Filler,
                MinW = 11, MaxW = 15, MinD = 11, MaxD = 15, MinCeilingDm = 70, MaxCeilingDm = 80,
                Tags = new[] { "power" },
                Equipment = new[] { new EquipmentDef { Id = "survey_winch", W = 2, D = 2, ObjectiveCandidate = true } }
            });
            catalog.Rooms.Add(new RoomArchetype
            {
                Id = "fan_station", Roles = RoomRole.Objective | RoomRole.Filler,
                MinW = 5, MaxW = 8, MinD = 5, MaxD = 8, Tags = new[] { "power" },
                Equipment = new[] { new EquipmentDef { Id = "shaft_fan", W = 2, ObjectiveCandidate = true } }
            });
            catalog.Rooms.Add(new RoomArchetype
            {
                Id = "ore_transfer", MinW = 5, MaxW = 10, MinD = 4, MaxD = 6, ColumnChance = 0.3
            });
            catalog.Facilities.Clear();
            catalog.Facilities.Add(new FacilityArchetype
            {
                Id = Excavation, MinFloors = 3, MaxFloors = 3, FloorDirection = -1, FloorHeightM = 9,
                MinSpine = 3, MaxSpine = 5, MinObjectives = 2, MaxObjectives = 3, MinLandmarks = 1,
                LoopChance = 0.65, Compactness = 0.75, MaxExtentM = 110,
                WeightKeys = new[] { "drill_chamber", "fan_station", "ore_transfer", "maintenance_closet" },
                Weights = new[] { 2.0, 3.0, 4.0, 1.0 }
            });
            return catalog;
        }
    }
}
