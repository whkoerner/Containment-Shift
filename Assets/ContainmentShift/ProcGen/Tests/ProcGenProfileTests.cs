using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public sealed class ProcGenProfileTests
    {
        internal static ProcGenProfile Default() => ProcGenProfile.LoadDefault(File.ReadAllText(Fixture(
            "Assets/ContainmentShift/ProcGen/Unity/Resources/ProcGen/CS_ProcGen_Profile_v1.json")));

        internal static string Fixture(string relative)
        {
            for (var dir = new DirectoryInfo(Directory.GetCurrentDirectory()); dir != null; dir = dir.Parent)
            {
                var path = Path.Combine(dir.FullName, relative);
                if (File.Exists(path)) return path;
            }
            throw new FileNotFoundException(relative);
        }

        [Test]
        public void EveryDefaultMatchesTheOwnerSpec()
        {
            var profile = Default();
            var matches = Regex.Matches(File.ReadAllText(Fixture("docs/procgen/CS_ProcGen_Design_Spec_v1.md")),
                @"`([a-z_]+)`\) \| (\d+)/10");
            var expected = matches.Cast<Match>().ToDictionary(m => m.Groups[1].Value, m => int.Parse(m.Groups[2].Value));
            Assert.That(expected.Count, Is.EqualTo(104));
            Assert.That(ProcGenSettings.All.Count, Is.EqualTo(104));
            Assert.That(ProcGenSettings.All.Select(s => s.Subsystem).Distinct().Count(), Is.EqualTo(9));
            foreach (var entry in ProcGenSettings.All)
            {
                Assert.That(profile.GetRating(entry.Id), Is.EqualTo(expected[entry.Id]), entry.Id);
                Assert.That(profile.ForSubsystem(entry.Subsystem)[entry.Id], Is.EqualTo(expected[entry.Id]));
                Assert.That(ProcGenCoverage.ForSetting(entry.Id), Is.Not.EqualTo(PreferenceCoverage.Implemented));
            }
            Assert.Throws<NotSupportedException>(() =>
                ((IDictionary<string, int>)profile.ForSubsystem(ProcGenSubsystem.Entities))["enemy_population"] = 10);
        }

        [Test]
        public void LegacyMigrationAndCanonicalRoundTripPinIdentity()
        {
            var profile = Default();
            var canonical = profile.ToCanonicalJson();
            Assert.That(profile.SchemaVersion, Is.EqualTo(2));
            Assert.That(ProcGenProfile.Parse(canonical).ToCanonicalJson(), Is.EqualTo(canonical));
            Assert.That(profile.Sha256, Is.EqualTo("444acd19d04d6b3f2bc5108bf85c378d35f2757e80a6f14c90968e9c9cb702aa"));
            Assert.That(profile.WithRating("enemy_population", 10).Sha256, Is.Not.EqualTo(profile.Sha256));
            Assert.That(profile.WithRating("enemy_population", 0).GetRating("enemy_population"), Is.Zero);
            Assert.That(profile.GetRating("enemy_population"), Is.EqualTo(4));
            Assert.That(new ProcGenCalibration(2, 1, 1).Sha256, Is.Not.EqualTo(ProcGenCalibration.Default.Sha256));
        }

        [Test]
        public void InvalidConfigurationsFailExplicitly()
        {
            var canonical = Default().ToCanonicalJson();
            string[] invalid =
            {
                canonical.Replace("\"enemy_population\":4", "\"enemy_population\":4,\"enemy_population\":4"),
                canonical.Replace("\"enemy_population\":4,", ""),
                canonical.Replace("enemy_population", "enemy_unknown"),
                canonical.Replace("\"enemy_population\":4", "\"enemy_population\":11"),
                canonical.Replace("\"enemy_population\":4", "\"enemy_population\":-1"),
                canonical.Replace("\"enemy_population\":4", "\"enemy_population\":4.0"),
                canonical.Replace("\"enemy_population\":4", "\"enemy_population\":\"4\""),
                canonical.Replace("\"enemy_population\":4", "\"enemy_population\":true"),
                canonical.Replace("\"schema_version\":2", "\"schema_version\":99"),
                canonical + "{}",
                canonical.Substring(0, canonical.Length - 1),
                new string(' ', 65537)
            };
            foreach (string text in invalid)
                Assert.Throws<FormatException>(() => ProcGenProfile.Parse(text), text.Length < 3000 ? text : "oversize");
        }

        [Test]
        public void CalibrationKeepsCountEligibilityPacingAndSpreadSeparate()
        {
            Assert.That(ProcGenCalibration.CatalogBreadth(0, 1, 5), Is.EqualTo(1));
            Assert.That(ProcGenCalibration.CatalogBreadth(10, 1, 5), Is.EqualTo(5));
            Assert.That(ProcGenCalibration.Count(4, 0, 5), Is.EqualTo(1));
            Assert.That(ProcGenCalibration.OpportunityIntervalTicks(8, 100, 20), Is.EqualTo(23));
            Assert.That(ProcGenCalibration.EligibleVariants(8, 1, 5), Is.EqualTo(4));
            Assert.That(ProcGenCalibration.Magnitude(10, 2, 4), Is.EqualTo(4));
            Assert.That(ProcGenCalibration.DistributionHalfWidth(8, 0, 50), Is.EqualTo(32));
            Assert.That(ProcGenCalibration.DependencyEdges(8, 2, 5), Is.EqualTo(4));
            Assert.That(ProcGenCalibration.GeneratedSlots(8, 0, 5), Is.EqualTo(3));
            Assert.Throws<ArgumentException>(() => ProcGenCalibration.Count(8, 6, 5));
        }
    }
}
