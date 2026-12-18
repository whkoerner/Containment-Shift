using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Globalization;
using System.Linq;
using System.Security.Cryptography;
using System.Text;

namespace ContainmentShift.ProcGen
{
    public interface IProcGenPreferences
    {
        int GetRating(string settingId);
        IReadOnlyDictionary<string, int> ForSubsystem(ProcGenSubsystem subsystem);
    }

    public sealed class ProcGenProfile : IProcGenPreferences
    {
        public const int CurrentSchema = 2;
        public const string OwnerProfileId = "cs-owner-procgen-v1";
        private const int MaxBytes = 64 * 1024;
        private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
        private readonly SortedDictionary<string, int> ratings;
        private readonly ReadOnlyDictionary<ProcGenSubsystem, IReadOnlyDictionary<string, int>> subsystems;

        private ProcGenProfile(string id, int revision, SortedDictionary<string, int> ratings)
        {
            Id = id;
            Revision = revision;
            this.ratings = ratings;
            subsystems = new ReadOnlyDictionary<ProcGenSubsystem, IReadOnlyDictionary<string, int>>(
                ProcGenSettings.All.GroupBy(s => s.Subsystem).ToDictionary(group => group.Key,
                    group => (IReadOnlyDictionary<string, int>)new ReadOnlyDictionary<string, int>(
                        group.ToDictionary(s => s.Id, s => ratings[s.Id], StringComparer.Ordinal))));
        }

        public string Id { get; }
        public int Revision { get; }
        public int SchemaVersion => CurrentSchema;
        public int GetRating(string settingId) => ratings[settingId];
        public IReadOnlyDictionary<string, int> ForSubsystem(ProcGenSubsystem subsystem) => subsystems[subsystem];

        public static ProcGenProfile LoadDefault(string ownerJson)
        {
            ProcGenProfile profile = Parse(ownerJson);
            if (profile.Id != OwnerProfileId || profile.Revision != 1)
                throw new FormatException("Expected the shipped owner profile revision 1.");
            return profile;
        }

        public static ProcGenProfile Parse(string json)
        {
            if (json == null || json.Length > MaxBytes || Utf8.GetByteCount(json) > MaxBytes)
                throw new FormatException("Profile is missing or exceeds 64 KiB.");

            var root = Fields(ProfileJson.Read(json));
            int schema = Integer(Require(root, "schema_version"));
            if (schema != 1 && schema != CurrentSchema)
                throw new FormatException($"Unsupported profile schema {schema}.");
            string id = StringValue(Require(root, "profile_id"));
            if (id.Length == 0 || id.Length > 64 || id.Any(c =>
                !(c >= 'a' && c <= 'z' || c >= '0' && c <= '9' || c == '-' || c == '_')))
                throw new FormatException("Invalid profile ID.");
            int revision = Integer(Require(root, "profile_revision"));
            if (revision < 1)
                throw new FormatException("Profile revision must be positive.");
            var values = new SortedDictionary<string, int>(StringComparer.Ordinal);
            if (schema == 1)
                ReadLegacyOwnerProfile(root, values);
            else
            {
                if (root.Count != 4)
                    throw new FormatException("Unexpected canonical profile member.");
                foreach (var pair in Fields(Require(root, "ratings")))
                    AddRating(values, pair.Key, Integer(pair.Value));
            }
            if (values.Count != ProcGenSettings.All.Count || ProcGenSettings.All.Any(s => !values.ContainsKey(s.Id)))
                throw new FormatException("Profile contains missing or unknown setting IDs.");
            return new ProcGenProfile(id, revision, values);
        }

        public ProcGenProfile WithRating(string id, int rating)
        {
            if (!ratings.ContainsKey(id))
                throw new ArgumentException("Unknown setting ID.", nameof(id));
            var copy = new SortedDictionary<string, int>(ratings, StringComparer.Ordinal);
            ValidateRating(rating);
            copy[id] = rating;
            return new ProcGenProfile(Id, Revision, copy);
        }

        public string ToCanonicalJson()
        {
            var result = new StringBuilder("{\"schema_version\":2,\"profile_id\":\"");
            result.Append(Id).Append("\",\"profile_revision\":")
                .Append(Revision.ToString(CultureInfo.InvariantCulture)).Append(",\"ratings\":{");
            bool first = true;
            foreach (var pair in ratings)
            {
                if (!first) result.Append(',');
                first = false;
                result.Append('"').Append(pair.Key).Append("\":")
                    .Append(pair.Value.ToString(CultureInfo.InvariantCulture));
            }
            return result.Append("}}").ToString();
        }

        public string Sha256 => ProfileIdentity.Hash(ToCanonicalJson());

        private static void ReadLegacyOwnerProfile(Dictionary<string, object> root, SortedDictionary<string, int> values)
        {
            if (root.Count != 7 || Integer(Require(root, "setting_count")) != ProcGenSettings.All.Count)
                throw new FormatException("Invalid legacy owner profile header.");
            StringValue(Require(root, "status"));
            var scale = Fields(Require(root, "rating_scale"));
            if (scale.Count != 3 || Integer(Require(scale, "min")) != 0 || Integer(Require(scale, "max")) != 10)
                throw new FormatException("Invalid legacy rating scale.");
            StringValue(Require(scale, "semantics"));
            string[] categoryNames = { "Overall generation", "Entities and enemies", "World and facility generation",
                "Engineering and infrastructure", "Loot, tools and physics", "Missions and objectives",
                "Horror and dynamic events", "Visuals, atmosphere and audio", "Economy and progression" };
            var seen = new HashSet<string>(StringComparer.Ordinal);
            var definitions = ProcGenSettings.All.ToDictionary(s => s.Id, StringComparer.Ordinal);
            foreach (var category in Array(Require(root, "categories")))
            {
                var group = Fields(category);
                string name = StringValue(Require(group, "name"));
                int categoryIndex = System.Array.IndexOf(categoryNames, name);
                if (group.Count != 2 || categoryIndex < 0 || !seen.Add(name))
                    throw new FormatException("Unknown or duplicate legacy category.");
                foreach (var setting in Array(Require(group, "settings")))
                {
                    var fields = Fields(setting);
                    string id = StringValue(Require(fields, "id"));
                    if (fields.Count != 5 || !definitions.TryGetValue(id, out var definition) ||
                        (int)definition.Subsystem != categoryIndex || StringValue(Require(fields, "kind")) !=
                        definition.Kind.ToString().ToLowerInvariant())
                        throw new FormatException($"Invalid legacy definition for {id}.");
                    StringValue(Require(fields, "label"));
                    StringValue(Require(fields, "interpretation"));
                    AddRating(values, id, Integer(Require(fields, "rating")));
                }
            }
        }

        private static void AddRating(IDictionary<string, int> values, string id, int rating)
        {
            if (values.ContainsKey(id))
                throw new FormatException($"Duplicate setting ID {id}.");
            ValidateRating(rating);
            values.Add(id, rating);
        }

        private static void ValidateRating(int rating)
        {
            if (rating < 0 || rating > 10)
                throw new FormatException("Ratings must be integers from 0 through 10.");
        }

        private static IEnumerable<object> Array(object element) =>
            element as List<object> ?? throw new FormatException("Expected a JSON array.");

        private static Dictionary<string, object> Fields(object element) =>
            element as Dictionary<string, object> ?? throw new FormatException("Expected a JSON object.");

        private static object Require(Dictionary<string, object> fields, string name) =>
            fields.TryGetValue(name, out var member) ? member : throw new FormatException($"Missing member {name}.");

        private static int Integer(object element) =>
            element is int number ? number : throw new FormatException("Expected a JSON integer.");

        private static string StringValue(object element) =>
            element as string ?? throw new FormatException("Expected a JSON string.");
    }

    internal static class ProfileIdentity
    {
        internal static string Hash(string canonicalText)
        {
            using (var sha = SHA256.Create())
            {
                return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(canonicalText)))
                    .Replace("-", "").ToLowerInvariant();
            }
        }
    }
}
