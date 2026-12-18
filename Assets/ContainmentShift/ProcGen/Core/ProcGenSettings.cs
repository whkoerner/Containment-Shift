using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;

namespace ContainmentShift.ProcGen
{
    public enum ProcGenSubsystem { Overall, Entities, Facility, Engineering, Loot, Mission, Horror, Presentation, Economy }
    public enum PreferenceKind { Variety, Variation, Quantity, Frequency, Availability, Spread, Intensity, Depth, Coherence, Mix }

    public readonly struct SettingDefinition
    {
        internal SettingDefinition(string id, ProcGenSubsystem subsystem, PreferenceKind kind)
        {
            Id = id;
            Subsystem = subsystem;
            Kind = kind;
        }

        public string Id { get; }
        public ProcGenSubsystem Subsystem { get; }
        public PreferenceKind Kind { get; }
    }

    public static class ProcGenSettings
    {
        private static readonly ReadOnlyCollection<SettingDefinition> Definitions = Array.AsReadOnly(new[]
        {
            new SettingDefinition("procedural_variety", ProcGenSubsystem.Overall, PreferenceKind.Variety),
            new SettingDefinition("procedural_content", ProcGenSubsystem.Overall, PreferenceKind.Mix),
            new SettingDefinition("mission_unpredictability", ProcGenSubsystem.Overall, PreferenceKind.Variation),
            new SettingDefinition("rare_combinations", ProcGenSubsystem.Overall, PreferenceKind.Variety),
            new SettingDefinition("difficulty_variation", ProcGenSubsystem.Overall, PreferenceKind.Spread),
            new SettingDefinition("emergent_gameplay", ProcGenSubsystem.Overall, PreferenceKind.Depth),
            new SettingDefinition("environment_realism", ProcGenSubsystem.Overall, PreferenceKind.Coherence),
            new SettingDefinition("enemy_species_variety", ProcGenSubsystem.Entities, PreferenceKind.Variety),
            new SettingDefinition("enemy_population", ProcGenSubsystem.Entities, PreferenceKind.Quantity),
            new SettingDefinition("creature_appearance", ProcGenSubsystem.Entities, PreferenceKind.Variation),
            new SettingDefinition("individual_traits", ProcGenSubsystem.Entities, PreferenceKind.Variation),
            new SettingDefinition("behavior_variation", ProcGenSubsystem.Entities, PreferenceKind.Variation),
            new SettingDefinition("enemy_abilities", ProcGenSubsystem.Entities, PreferenceKind.Variety),
            new SettingDefinition("enemy_spawn_variation", ProcGenSubsystem.Entities, PreferenceKind.Variation),
            new SettingDefinition("enemy_groups", ProcGenSubsystem.Entities, PreferenceKind.Variation),
            new SettingDefinition("rare_boss_entities", ProcGenSubsystem.Entities, PreferenceKind.Frequency),
            new SettingDefinition("mimicry_deception", ProcGenSubsystem.Entities, PreferenceKind.Depth),
            new SettingDefinition("passive_entities", ProcGenSubsystem.Entities, PreferenceKind.Quantity),
            new SettingDefinition("entity_interactions", ProcGenSubsystem.Entities, PreferenceKind.Depth),
            new SettingDefinition("region_variety", ProcGenSubsystem.Facility, PreferenceKind.Variety),
            new SettingDefinition("biome_variety", ProcGenSubsystem.Facility, PreferenceKind.Variety),
            new SettingDefinition("facility_types", ProcGenSubsystem.Facility, PreferenceKind.Variety),
            new SettingDefinition("facility_size_variation", ProcGenSubsystem.Facility, PreferenceKind.Spread),
            new SettingDefinition("floor_count", ProcGenSubsystem.Facility, PreferenceKind.Quantity),
            new SettingDefinition("room_shapes", ProcGenSubsystem.Facility, PreferenceKind.Variety),
            new SettingDefinition("room_purposes", ProcGenSubsystem.Facility, PreferenceKind.Variety),
            new SettingDefinition("corridor_branching", ProcGenSubsystem.Facility, PreferenceKind.Depth),
            new SettingDefinition("alternative_routes", ProcGenSubsystem.Facility, PreferenceKind.Availability),
            new SettingDefinition("verticality", ProcGenSubsystem.Facility, PreferenceKind.Depth),
            new SettingDefinition("secret_areas", ProcGenSubsystem.Facility, PreferenceKind.Frequency),
            new SettingDefinition("landmarks", ProcGenSubsystem.Facility, PreferenceKind.Availability),
            new SettingDefinition("exterior_environments", ProcGenSubsystem.Facility, PreferenceKind.Availability),
            new SettingDefinition("underground_environments", ProcGenSubsystem.Facility, PreferenceKind.Availability),
            new SettingDefinition("electrical_variation", ProcGenSubsystem.Engineering, PreferenceKind.Variety),
            new SettingDefinition("fluid_variation", ProcGenSubsystem.Engineering, PreferenceKind.Variety),
            new SettingDefinition("ventilation_variation", ProcGenSubsystem.Engineering, PreferenceKind.Variety),
            new SettingDefinition("machinery_variety", ProcGenSubsystem.Engineering, PreferenceKind.Variety),
            new SettingDefinition("equipment_placement", ProcGenSubsystem.Engineering, PreferenceKind.Variation),
            new SettingDefinition("infrastructure_complexity", ProcGenSubsystem.Engineering, PreferenceKind.Depth),
            new SettingDefinition("engineering_solutions", ProcGenSubsystem.Engineering, PreferenceKind.Availability),
            new SettingDefinition("failure_frequency", ProcGenSubsystem.Engineering, PreferenceKind.Frequency),
            new SettingDefinition("failure_types", ProcGenSubsystem.Engineering, PreferenceKind.Variety),
            new SettingDefinition("cascade_complexity", ProcGenSubsystem.Engineering, PreferenceKind.Depth),
            new SettingDefinition("disaster_severity", ProcGenSubsystem.Engineering, PreferenceKind.Intensity),
            new SettingDefinition("repair_methods", ProcGenSubsystem.Engineering, PreferenceKind.Variety),
            new SettingDefinition("hazard_variety", ProcGenSubsystem.Engineering, PreferenceKind.Variety),
            new SettingDefinition("loot_types", ProcGenSubsystem.Loot, PreferenceKind.Variety),
            new SettingDefinition("loot_abundance", ProcGenSubsystem.Loot, PreferenceKind.Quantity),
            new SettingDefinition("loot_placement", ProcGenSubsystem.Loot, PreferenceKind.Variation),
            new SettingDefinition("rare_valuables", ProcGenSubsystem.Loot, PreferenceKind.Availability),
            new SettingDefinition("tool_variety", ProcGenSubsystem.Loot, PreferenceKind.Variety),
            new SettingDefinition("item_characteristics", ProcGenSubsystem.Loot, PreferenceKind.Variation),
            new SettingDefinition("item_shape", ProcGenSubsystem.Loot, PreferenceKind.Variation),
            new SettingDefinition("physical_properties", ProcGenSubsystem.Loot, PreferenceKind.Variation),
            new SettingDefinition("fragility", ProcGenSubsystem.Loot, PreferenceKind.Availability),
            new SettingDefinition("destruction", ProcGenSubsystem.Loot, PreferenceKind.Availability),
            new SettingDefinition("resource_scarcity", ProcGenSubsystem.Loot, PreferenceKind.Intensity),
            new SettingDefinition("cooperative_carrying", ProcGenSubsystem.Loot, PreferenceKind.Availability),
            new SettingDefinition("mission_types", ProcGenSubsystem.Mission, PreferenceKind.Variety),
            new SettingDefinition("objective_variety", ProcGenSubsystem.Mission, PreferenceKind.Variety),
            new SettingDefinition("objective_count", ProcGenSubsystem.Mission, PreferenceKind.Quantity),
            new SettingDefinition("optional_objectives", ProcGenSubsystem.Mission, PreferenceKind.Availability),
            new SettingDefinition("alternative_completion", ProcGenSubsystem.Mission, PreferenceKind.Availability),
            new SettingDefinition("mission_duration", ProcGenSubsystem.Mission, PreferenceKind.Spread),
            new SettingDefinition("complications", ProcGenSubsystem.Mission, PreferenceKind.Variation),
            new SettingDefinition("extraction_location", ProcGenSubsystem.Mission, PreferenceKind.Variation),
            new SettingDefinition("extraction_conditions", ProcGenSubsystem.Mission, PreferenceKind.Variety),
            new SettingDefinition("time_pressure", ProcGenSubsystem.Mission, PreferenceKind.Intensity),
            new SettingDefinition("risk_reward", ProcGenSubsystem.Mission, PreferenceKind.Variation),
            new SettingDefinition("mission_endings", ProcGenSubsystem.Mission, PreferenceKind.Variety),
            new SettingDefinition("encounter_frequency", ProcGenSubsystem.Horror, PreferenceKind.Frequency),
            new SettingDefinition("event_variety", ProcGenSubsystem.Horror, PreferenceKind.Variety),
            new SettingDefinition("psychological_horror", ProcGenSubsystem.Horror, PreferenceKind.Intensity),
            new SettingDefinition("environmental_storytelling", ProcGenSubsystem.Horror, PreferenceKind.Variety),
            new SettingDefinition("anomalies", ProcGenSubsystem.Horror, PreferenceKind.Availability),
            new SettingDefinition("sudden_scares", ProcGenSubsystem.Horror, PreferenceKind.Frequency),
            new SettingDefinition("slow_tension", ProcGenSubsystem.Horror, PreferenceKind.Intensity),
            new SettingDefinition("false_alarms", ProcGenSubsystem.Horror, PreferenceKind.Availability),
            new SettingDefinition("unexpected_equipment", ProcGenSubsystem.Horror, PreferenceKind.Variation),
            new SettingDefinition("safe_area_variation", ProcGenSubsystem.Horror, PreferenceKind.Variation),
            new SettingDefinition("catastrophic_events", ProcGenSubsystem.Horror, PreferenceKind.Frequency),
            new SettingDefinition("interior_decoration", ProcGenSubsystem.Presentation, PreferenceKind.Variety),
            new SettingDefinition("architectural_style", ProcGenSubsystem.Presentation, PreferenceKind.Variety),
            new SettingDefinition("materials_textures", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("color_palette", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("lighting_configs", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("visibility", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("deterioration", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("fog", ProcGenSubsystem.Presentation, PreferenceKind.Intensity),
            new SettingDefinition("weather", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("ambient_audio", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("machinery_audio", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("music_events", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("signage_details", ProcGenSubsystem.Presentation, PreferenceKind.Variation),
            new SettingDefinition("shop_inventory", ProcGenSubsystem.Economy, PreferenceKind.Variation),
            new SettingDefinition("item_prices", ProcGenSubsystem.Economy, PreferenceKind.Spread),
            new SettingDefinition("contract_variety", ProcGenSubsystem.Economy, PreferenceKind.Variety),
            new SettingDefinition("mission_rewards", ProcGenSubsystem.Economy, PreferenceKind.Spread),
            new SettingDefinition("upgrade_availability", ProcGenSubsystem.Economy, PreferenceKind.Variation),
            new SettingDefinition("region_progression", ProcGenSubsystem.Economy, PreferenceKind.Variation),
            new SettingDefinition("persistent_consequences", ProcGenSubsystem.Economy, PreferenceKind.Depth),
            new SettingDefinition("lore_variety", ProcGenSubsystem.Economy, PreferenceKind.Variety),
            new SettingDefinition("rare_discoveries", ProcGenSubsystem.Economy, PreferenceKind.Variety),
            new SettingDefinition("campaign_events", ProcGenSubsystem.Economy, PreferenceKind.Variety),
        });

        public static IReadOnlyList<SettingDefinition> All => Definitions;
    }
}
