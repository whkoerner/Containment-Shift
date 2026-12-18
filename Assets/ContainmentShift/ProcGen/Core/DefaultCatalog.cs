namespace ContainmentShift.ProcGen
{
    /// <summary>
    /// Placeholder content for the foundation. It is data, not generator logic: a later catalog loaded from
    /// ScriptableObjects or JSON replaces it without changing any generator.
    /// </summary>
    public static class DefaultCatalog
    {
        private static EquipmentDef Eq(string id, int w, int d, bool wall = true, double chance = 1, int min = 1, int max = 1, bool objective = false) =>
            new EquipmentDef { Id = id, W = w, D = d, AgainstWall = wall, Chance = chance, MinCount = min, MaxCount = max, ObjectiveCandidate = objective };

        public static ContentCatalog Create()
        {
            var c = new ContentCatalog { Version = "content-0.1.0" };

            c.Rooms.Add(new RoomArchetype { Id = "entry_lobby", Roles = RoomRole.Entry, MinW = 6, MaxW = 10, MinD = 6, MaxD = 10, MinCeilingDm = 32, MaxCeilingDm = 40, LootPerRoom = 0,
                Equipment = new[] { Eq("security_desk", 3, 1), Eq("bench", 2, 1, true, 0.6, 1, 2) } });
            c.Rooms.Add(new RoomArchetype { Id = "extraction_bay", Roles = RoomRole.Extraction, MinW = 6, MaxW = 9, MinD = 6, MaxD = 9, MinCeilingDm = 36, MaxCeilingDm = 45, LootPerRoom = 0,
                Tags = new[] { "power" }, Equipment = new[] { Eq("lift_console", 1, 1, true, 1, 1, 1, true), Eq("cargo_crate", 2, 2, false, 0.7, 1, 2) } });
            c.Rooms.Add(new RoomArchetype { Id = "stairwell", Roles = RoomRole.Stair, MinW = 4, MaxW = 4, MinD = 6, MaxD = 6, MinCeilingDm = 30, MaxCeilingDm = 30, LootPerRoom = 0 });
            c.Rooms.Add(new RoomArchetype { Id = "corridor", Roles = RoomRole.Corridor, MinW = 3, MaxW = 3, MinD = 3, MaxD = 10, MinCeilingDm = 28, MaxCeilingDm = 32, LootPerRoom = 0.15,
                Tags = new[] { "power" } });

            c.Rooms.Add(new RoomArchetype { Id = "pump_hall", Roles = RoomRole.Landmark | RoomRole.Objective | RoomRole.Filler, MinW = 10, MaxW = 16, MinD = 10, MaxD = 16,
                MinCeilingDm = 50, MaxCeilingDm = 80, ColumnChance = 0.8, PlatformChance = 0.6, LootPerRoom = 0.8, MaxPerFacility = 2, Tags = new[] { "water", "power", "steam" },
                Equipment = new[] { Eq("pump", 2, 3, false, 1, 1, 3, true), Eq("valve_manifold", 2, 1, true, 0.9, 1, 2, true), Eq("pressure_gauge", 1, 1, true, 0.9, 1, 3) } });
            c.Rooms.Add(new RoomArchetype { Id = "control_room", Roles = RoomRole.Landmark | RoomRole.Objective | RoomRole.Filler, MinW = 6, MaxW = 10, MinD = 6, MaxD = 9,
                MinCeilingDm = 30, MaxCeilingDm = 36, LootPerRoom = 0.6, MaxPerFacility = 2, Tags = new[] { "power", "observation" },
                Equipment = new[] { Eq("control_desk", 4, 1, true, 1, 1, 2, true), Eq("server_rack", 1, 2, true, 0.5, 1, 2), Eq("chair", 1, 1, false, 0.8, 1, 3) } });
            c.Rooms.Add(new RoomArchetype { Id = "lab", Roles = RoomRole.Objective | RoomRole.Filler, MinW = 6, MaxW = 11, MinD = 6, MaxD = 10, MinCeilingDm = 30, MaxCeilingDm = 38,
                PartitionChance = 0.35, LootPerRoom = 1.2, Tags = new[] { "power", "chemical", "water" },
                Equipment = new[] { Eq("lab_bench", 3, 1, true, 1, 1, 3), Eq("fume_hood", 2, 1, true, 0.6, 1, 1), Eq("specimen_tank", 2, 2, false, 0.4, 1, 2, true) } });
            c.Rooms.Add(new RoomArchetype { Id = "storage", Roles = RoomRole.Filler, MinW = 4, MaxW = 9, MinD = 4, MaxD = 9, MinCeilingDm = 30, MaxCeilingDm = 42,
                LootPerRoom = 1.6, Equipment = new[] { Eq("shelf", 3, 1, true, 1, 1, 4), Eq("crate", 1, 1, false, 0.8, 1, 4) } });
            c.Rooms.Add(new RoomArchetype { Id = "electrical", Roles = RoomRole.Objective | RoomRole.Filler, MinW = 4, MaxW = 7, MinD = 4, MaxD = 7, MinCeilingDm = 28, MaxCeilingDm = 34,
                LootPerRoom = 0.4, MaxPerFacility = 3, Tags = new[] { "power" },
                Equipment = new[] { Eq("breaker_panel", 2, 1, true, 1, 1, 2, true), Eq("transformer", 2, 2, false, 0.5, 1, 1) } });
            c.Rooms.Add(new RoomArchetype { Id = "office", Roles = RoomRole.Filler, MinW = 4, MaxW = 8, MinD = 4, MaxD = 7, MinCeilingDm = 28, MaxCeilingDm = 32,
                LootPerRoom = 0.9, PartitionChance = 0.2, Tags = new[] { "power" },
                Equipment = new[] { Eq("desk", 2, 1, true, 1, 1, 3), Eq("filing_cabinet", 1, 1, true, 0.7, 1, 3) } });
            c.Rooms.Add(new RoomArchetype { Id = "boiler_room", Roles = RoomRole.Landmark | RoomRole.Objective | RoomRole.Filler, MinW = 8, MaxW = 12, MinD = 8, MaxD = 12,
                MinCeilingDm = 45, MaxCeilingDm = 65, ColumnChance = 0.4, PlatformChance = 0.4, LootPerRoom = 0.5, MaxPerFacility = 1, Tags = new[] { "steam", "gas", "power" },
                Equipment = new[] { Eq("boiler", 3, 3, false, 1, 1, 2, true), Eq("gas_line_valve", 1, 1, true, 1, 1, 2, true) } });
            c.Rooms.Add(new RoomArchetype { Id = "maintenance_closet", Roles = RoomRole.Filler, MinW = 3, MaxW = 4, MinD = 3, MaxD = 5, MinCeilingDm = 26, MaxCeilingDm = 30,
                LootPerRoom = 0.7, Tags = new[] { "water" }, Equipment = new[] { Eq("tool_rack", 2, 1, true, 0.8, 1, 1) } });
            c.Rooms.Add(new RoomArchetype { Id = "observation_gallery", Roles = RoomRole.Filler, MinW = 4, MaxW = 10, MinD = 3, MaxD = 5, MinCeilingDm = 30, MaxCeilingDm = 34,
                LootPerRoom = 0.3, MaxPerFacility = 2, Tags = new[] { "observation" }, Equipment = new[] { Eq("bench", 2, 1, true, 0.5, 1, 1) } });
            c.Rooms.Add(new RoomArchetype { Id = "server_room", Roles = RoomRole.Objective | RoomRole.Filler, MinW = 5, MaxW = 9, MinD = 5, MaxD = 9, MinCeilingDm = 28, MaxCeilingDm = 32,
                ColumnChance = 0.2, LootPerRoom = 0.6, MaxPerFacility = 2, Tags = new[] { "power" },
                Equipment = new[] { Eq("server_rack", 1, 2, false, 1, 2, 6, true), Eq("cooling_unit", 2, 1, true, 0.6, 1, 1) } });
            c.Rooms.Add(new RoomArchetype { Id = "chemical_store", Roles = RoomRole.Filler | RoomRole.Objective, MinW = 4, MaxW = 7, MinD = 4, MaxD = 7, MinCeilingDm = 30, MaxCeilingDm = 34,
                LootPerRoom = 0.8, MaxPerFacility = 2, Tags = new[] { "chemical" },
                Equipment = new[] { Eq("drum_rack", 2, 1, true, 1, 1, 3), Eq("spill_station", 1, 1, true, 0.6, 1, 1, true) } });

            c.Hazards.Add(new HazardDef { Id = "steam_leak", RequiresAnyTag = new[] { "steam" }, Weight = 1 });
            c.Hazards.Add(new HazardDef { Id = "flooding", RequiresAnyTag = new[] { "water" }, Weight = 1 });
            c.Hazards.Add(new HazardDef { Id = "live_wiring", RequiresAnyTag = new[] { "power" }, Weight = 0.8 });
            c.Hazards.Add(new HazardDef { Id = "gas_pocket", RequiresAnyTag = new[] { "gas" }, Weight = 1 });
            c.Hazards.Add(new HazardDef { Id = "toxic_spill", RequiresAnyTag = new[] { "chemical" }, Weight = 1 });

            c.Loot.Add(new LootDef { Id = "scrap_valve", Weight = 3, MinValue = 10, MaxValue = 30 });
            c.Loot.Add(new LootDef { Id = "data_drive", Weight = 1.5, MinValue = 40, MaxValue = 90 });
            c.Loot.Add(new LootDef { Id = "specimen_jar", Weight = 1, MinValue = 60, MaxValue = 140 });
            c.Loot.Add(new LootDef { Id = "copper_coil", Weight = 2.5, MinValue = 15, MaxValue = 45 });

            c.Enemies.Add(new EnemyDef { Id = "stalker", Weight = 1, MinEntrySteps = 4 });
            c.Enemies.Add(new EnemyDef { Id = "crawler", Weight = 1.5, MinEntrySteps = 3 });

            c.Facilities.Add(new FacilityArchetype
            {
                Id = "pump_annex", MinFloors = 1, MaxFloors = 2, FloorDirection = 1, MinSpine = 3, MaxSpine = 6, BranchChance = 0.55, MaxBranchDepth = 2, LoopChance = 0.5, Compactness = 0.6,
                MinObjectives = 1, MaxObjectives = 2, MinLandmarks = 1, MaxExtentM = 90, HazardDensity = 0.15, MinEnemies = 0, MaxEnemies = 1,
                WeightKeys = new[] { "pump_hall", "control_room", "storage", "electrical", "office", "maintenance_closet", "observation_gallery", "boiler_room", "lab" },
                Weights = new[] { 2.0, 1.2, 2.0, 1.5, 1.0, 1.2, 0.6, 0.6, 0.4 },
            });
            c.Facilities.Add(new FacilityArchetype
            {
                Id = "research_wing", MinFloors = 2, MaxFloors = 3, FloorDirection = 1, MinSpine = 3, MaxSpine = 5, BranchChance = 0.7, MaxBranchDepth = 3, LoopChance = 0.55, Compactness = 0.8,
                MinObjectives = 2, MaxObjectives = 3, MinLandmarks = 1, MaxExtentM = 100, HazardDensity = 0.2, MinEnemies = 1, MaxEnemies = 2,
                WeightKeys = new[] { "lab", "office", "server_room", "storage", "chemical_store", "control_room", "observation_gallery", "electrical", "maintenance_closet" },
                Weights = new[] { 3.0, 2.0, 1.2, 1.0, 1.0, 1.0, 1.0, 0.8, 0.8 },
            });
            c.Facilities.Add(new FacilityArchetype
            {
                Id = "deep_plant", MinFloors = 2, MaxFloors = 4, FloorDirection = -1, MinSpine = 2, MaxSpine = 5, BranchChance = 0.45, MaxBranchDepth = 2, LoopChance = 0.3, Compactness = 0.3,
                MinObjectives = 2, MaxObjectives = 4, MinLandmarks = 2, MaxExtentM = 110, HazardDensity = 0.3, MinEnemies = 1, MaxEnemies = 3,
                WeightKeys = new[] { "pump_hall", "boiler_room", "electrical", "maintenance_closet", "storage", "control_room", "chemical_store", "server_room" },
                Weights = new[] { 2.0, 1.0, 2.0, 2.0, 1.5, 1.0, 0.8, 0.5 },
            });
            return c;
        }
    }
}
