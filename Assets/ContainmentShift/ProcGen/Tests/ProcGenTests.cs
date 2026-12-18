using System;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    /// <summary>
    /// Engine-free generator tests. They run in the Unity Test Runner (EditMode) and under plain .NET
    /// (tools/procgen/tests). Seed counts are kept moderate so the suite stays fast; tools/procgen runs the large sweeps.
    /// </summary>
    public class ProcGenTests
    {
        private static readonly string[] Archetypes = { "pump_annex", "research_wing", "deep_plant" };
        private static ContentCatalog Cat() => DefaultCatalog.Create();
        private static ulong SeedFor(int i) => SeedTree.Facility(SeedTree.Region(7, i % 17, i / 17), (ulong)i);

        // ---------------------------------------------------------------- seeds

        [Test]
        public void SeedSpecMatchesGoldenValues()
        {
            // Golden values were cross-checked with an independent Python implementation of the spec in Seeds.cs.
            // If one of these changes, every existing seed produces a different world: bump the generator version.
            Assert.AreEqual(0x4FFB24112EA3965FUL, Seeds.Fnv1a64("containment"));
            Assert.AreEqual(0x0B712BC88D3D9D2EUL, Seeds.Derive(1, "facility", 0));
            Assert.AreEqual(0x073B4B7F83A5D5DFUL, SeedTree.Region(42, -3, 7));
            var r = new Rng(12345);
            Assert.AreEqual(0xBE6A36374160D49BUL, r.NextULong());
            Assert.AreEqual(0x214AAA0637A688C6UL, r.NextULong());
        }

        [Test]
        public void GeneratorOutputMatchesGolden()
        {
            // Pinned output of pg-0.2.0 with content-0.1.0 (pg-0.1.0 was 0x86022B737CB958B6; 0.2.0 moved stairwell doors to short walls). A change here means saved seeds now build different
            // facilities: bump FacilityGenerator.Version and record it in the vault before updating this value.
            // Running this test in Unity (Mono/IL2CPP) as well as .NET is the cross-runtime determinism check.
            GenerationResult res = FacilityGenerator.Generate(Cat(), "pump_annex", 0xC0FFEE);
            Assert.AreEqual(25, res.Layout.Rooms.Count);
            Assert.AreEqual(0x95CAC9477FF0677BUL, Manifest.Hash(res.Layout));
            Assert.AreEqual(0x6CA766AB0A91CD05UL, Cat().Hash());
        }

        [Test]
        public void GeneratorMatchesCommittedHashFile()
        {
            // Cross-runtime determinism: docs/procgen/hashes-dotnet-1000.txt was written by plain .NET 8.
            // In Unity this proves Mono (and later IL2CPP) builds the same 3,000 facilities byte for byte.
            string dir = System.IO.Directory.GetCurrentDirectory(), file = null;
            for (int up = 0; up < 6 && dir != null && file == null; up++, dir = System.IO.Path.GetDirectoryName(dir))
            {
                string candidate = System.IO.Path.Combine(dir, "docs", "procgen", "hashes-dotnet-1000.txt");
                if (System.IO.File.Exists(candidate)) file = candidate;
            }
            Assert.IsNotNull(file, "docs/procgen/hashes-dotnet-1000.txt not found above " + System.IO.Directory.GetCurrentDirectory());
            ContentCatalog cat = Cat();
            int checkedLines = 0, mismatches = 0;
            string first = null;
            var perArchetype = new Dictionary<string, int>();
            foreach (string line in System.IO.File.ReadAllLines(file))
            {
                string[] p = line.Split(' ');
                if (p.Length < 5) continue;
                int i = perArchetype.TryGetValue(p[0], out int k) ? k : 0;
                perArchetype[p[0]] = i + 1;
                ulong seed = SeedTree.Facility(SeedTree.Region(1, i % 1000 - 500, i / 1000), (ulong)i);
                Assert.AreEqual(p[1], Seeds.Hex(seed), "seed derivation differs at " + p[0] + " #" + i);
                GenerationResult res = FacilityGenerator.Generate(cat, p[0], seed);
                string got = res.Success ? Seeds.Hex(Manifest.Hash(res.Layout)) : "FAILED";
                if (got != p[2]) { mismatches++; first = first ?? (p[0] + " " + p[1] + " expected " + p[2] + " got " + got); }
                checkedLines++;
            }
            Assert.AreEqual(3000, checkedLines);
            Assert.AreEqual(0, mismatches, first);
        }

        [Test]
        public void ChildSeedsDoNotCollideAndDependOnLabelAndIndex()
        {
            var seen = new HashSet<ulong>();
            string[] labels = { "room", "object", "loot", "hazards", "floor" };
            foreach (string label in labels)
                for (ulong i = 0; i < 20000; i++) Assert.IsTrue(seen.Add(Seeds.Derive(99, label, i)), label + " " + i);
            Assert.AreNotEqual(Seeds.Derive(99, "room", 1), Seeds.Derive(100, "room", 1));
        }

        [Test]
        public void NeighbouringRegionsAreDistinctAndIndependent()
        {
            var seen = new HashSet<ulong>();
            for (int x = -50; x <= 50; x++)
                for (int z = -50; z <= 50; z++) Assert.IsTrue(seen.Add(SeedTree.Region(1, x, z)));
            Assert.AreEqual(SeedTree.Region(1, 3, -4), SeedTree.Region(1, 3, -4));
        }

        [Test]
        public void RangeStaysInBoundsAndIsRoughlyUniform()
        {
            var r = new Rng(5);
            var counts = new int[7];
            for (int i = 0; i < 70000; i++) { int v = r.Range(0, 7); Assert.IsTrue(v >= 0 && v < 7); counts[v]++; }
            foreach (int c in counts) Assert.IsTrue(c > 9500 && c < 10500, "bucket " + c);
            Assert.AreEqual(3, r.Range(3, 3));
            Assert.AreEqual(-1, r.Weighted(new double[] { 0, -1 }));
        }

        [Test]
        public void ParseMasterSeedAcceptsDecimalHexAndText()
        {
            Assert.AreEqual(18446744073709551615UL, Seeds.ParseMasterSeed("18446744073709551615"));
            Assert.AreEqual(0xABCUL, Seeds.ParseMasterSeed("0xabc"));
            Assert.AreEqual(Seeds.ParseMasterSeed("hello world"), Seeds.ParseMasterSeed("hello world"));
            Assert.AreNotEqual(Seeds.ParseMasterSeed("hello world"), Seeds.ParseMasterSeed("hello world!"));
        }

        // ---------------------------------------------------------------- catalog

        [Test]
        public void DefaultCatalogIsValid()
        {
            List<string> errors = Cat().Validate();
            Assert.AreEqual(0, errors.Count, string.Join("; ", errors));
        }

        [Test]
        public void CatalogValidationCatchesBadContent()
        {
            ContentCatalog c = Cat();
            c.Rooms.Add(new RoomArchetype { Id = "bad room", MinW = 1 });
            c.Facilities[0].WeightKeys = c.Facilities[0].WeightKeys.Concat(new[] { "missing" }).ToArray();
            List<string> errors = c.Validate();
            Assert.IsTrue(errors.Any(e => e.Contains("space")));
            Assert.IsTrue(errors.Any(e => e.Contains("invalid size")));
            Assert.IsTrue(errors.Any(e => e.Contains("differ in length")));
        }

        // ---------------------------------------------------------------- generation

        [Test]
        public void GenerationIsDeterministic()
        {
            ContentCatalog cat = Cat();
            foreach (string a in Archetypes)
                for (int i = 0; i < 60; i++)
                {
                    string m1 = Manifest.Serialize(FacilityGenerator.Generate(cat, a, SeedFor(i)).Layout);
                    string m2 = Manifest.Serialize(FacilityGenerator.Generate(Cat(), a, SeedFor(i)).Layout);
                    Assert.AreEqual(m1, m2, a + " seed " + i);
                }
        }

        [Test]
        public void EverySeedProducesAValidReachableFacility()
        {
            ContentCatalog cat = Cat();
            foreach (string a in Archetypes)
                for (int i = 0; i < 300; i++)
                {
                    ulong seed = SeedFor(i);
                    GenerationResult res = FacilityGenerator.Generate(cat, a, seed);
                    Assert.IsTrue(res.Success, a + " " + Seeds.Hex(seed) + ": " + string.Join(" | ", res.RejectedReasons));
                    FacilityLayout L = res.Layout;
                    List<string> errors = LayoutValidator.Validate(L, cat);
                    Assert.AreEqual(0, errors.Count, a + " " + Seeds.Hex(seed) + ": " + string.Join("; ", errors));
                    int[] dist = FacilityGenerator.Distances(L, L.Entry);
                    Assert.IsTrue(dist[L.Extraction] > 0);
                    foreach (int o in L.ObjectiveRooms) Assert.IsTrue(dist[o] > 0);
                    Assert.IsTrue(res.AttemptsUsed <= new GeneratorOptions().MaxAttempts + 1);
                }
        }

        [Test]
        public void ManifestRoundTripsExactly()
        {
            ContentCatalog cat = Cat();
            foreach (string a in Archetypes)
                for (int i = 0; i < 40; i++)
                {
                    string text = Manifest.Serialize(FacilityGenerator.Generate(cat, a, SeedFor(i)).Layout);
                    FacilityLayout parsed = Manifest.Parse(text);
                    Assert.AreEqual(text, Manifest.Serialize(parsed));
                    Assert.AreEqual(0, LayoutValidator.Validate(parsed, cat).Count);
                }
        }

        [Test]
        public void CorruptManifestsAreRejected()
        {
            ContentCatalog cat = Cat();
            string text = Manifest.Serialize(FacilityGenerator.Generate(cat, "pump_annex", 0xC0FFEE).Layout);
            Assert.Throws<FormatException>(() => Manifest.Parse(text.Replace("end\n", "")));
            Assert.Throws<FormatException>(() => Manifest.Parse("CSPG 9\nend\n"));
            Assert.Throws<FormatException>(() => Manifest.Parse(text.Replace("\nroom 1 ", "\nroom 7 ")));

            // A door moved off its wall parses, but the validator rejects it.
            FacilityLayout L = Manifest.Parse(text);
            Connection door = L.Connections.First(c => c.Kind == ConnectionKind.Door);
            door.Line += 1;
            Assert.IsTrue(LayoutValidator.Validate(L, cat).Any(e => e.StartsWith("door:")));
        }

        [Test]
        public void ValidatorCatchesOverlapDisconnectionAndUnsourcedHazards()
        {
            ContentCatalog cat = Cat();
            FacilityLayout L = FacilityGenerator.Generate(cat, "pump_annex", 0xBEEF).Layout;

            FacilityLayout overlap = Manifest.Parse(Manifest.Serialize(L));
            Room a = overlap.Rooms[1], b = overlap.Rooms.First(r => r.Id != 1 && r.Floor == a.Floor && r.Id != overlap.Entry);
            b.Rect = new GridRect(a.Rect.X, a.Rect.Z, b.Rect.W, b.Rect.D);
            b.Cells = new byte[b.Rect.W * b.Rect.D];
            Assert.IsTrue(LayoutValidator.Validate(overlap, cat).Any(e => e.StartsWith("overlap:")));

            FacilityLayout cut = Manifest.Parse(Manifest.Serialize(L));
            cut.Connections.RemoveAll(c => c.A == cut.Extraction || c.B == cut.Extraction);
            Assert.IsTrue(LayoutValidator.Validate(cut, cat).Any(e => e.StartsWith("connectivity:") || e.StartsWith("extraction:")));

            FacilityLayout gas = Manifest.Parse(Manifest.Serialize(L));
            gas.Items.Add(new PlacedItem { Kind = ItemKind.Hazard, DefId = "gas_pocket", Room = gas.Entry, W = 1, D = 1 });
            Assert.IsTrue(LayoutValidator.Validate(gas, cat).Any(e => e.StartsWith("hazard:")));
        }

        [Test]
        public void ImpossibleConfigurationTerminatesWithoutALayout()
        {
            ContentCatalog cat = Cat();
            cat.Facilities[0].MaxExtentM = 12;   // far too small for the spine
            GenerationResult res = FacilityGenerator.Generate(cat, cat.Facilities[0].Id, 1, new GeneratorOptions { MaxAttempts = 5 });
            Assert.IsFalse(res.Success);
            Assert.AreEqual(6, res.AttemptsUsed);
            Assert.AreEqual(6, res.RejectedReasons.Count);
        }

        // ---------------------------------------------------------------- stream isolation and extensibility

        private static string Structure(FacilityLayout L, params ItemKind[] ignore)
        {
            var copy = Manifest.Parse(Manifest.Serialize(L));
            copy.CatalogHash = 0;
            copy.CatalogVersion = "x";
            copy.Items.RemoveAll(i => ignore.Contains(i.Kind));
            return Manifest.Serialize(copy);
        }

        [Test]
        public void NewLootContentDoesNotMoveRoomsObjectivesOrHazards()
        {
            ContentCatalog baseCat = Cat(), more = Cat();
            more.Loot.Add(new LootDef { Id = "gold_watch", Weight = 5, MinValue = 200, MaxValue = 400 });
            Assert.AreNotEqual(baseCat.Hash(), more.Hash());
            int lootChanged = 0;
            for (int i = 0; i < 40; i++)
            {
                FacilityLayout x = FacilityGenerator.Generate(baseCat, "research_wing", SeedFor(i)).Layout;
                FacilityLayout y = FacilityGenerator.Generate(more, "research_wing", SeedFor(i)).Layout;
                Assert.AreEqual(Structure(x, ItemKind.Loot), Structure(y, ItemKind.Loot), "seed " + i);
                if (Structure(x) != Structure(y)) lootChanged++;
            }
            Assert.IsTrue(lootChanged > 30, "new loot should actually appear: " + lootChanged);
        }

        [Test]
        public void NewHazardContentDoesNotMoveRoomsObjectivesOrLoot()
        {
            ContentCatalog baseCat = Cat(), more = Cat();
            more.Hazards.Add(new HazardDef { Id = "electrical_arc", RequiresAnyTag = new[] { "power" }, Weight = 3 });
            for (int i = 0; i < 40; i++)
            {
                FacilityLayout x = FacilityGenerator.Generate(baseCat, "pump_annex", SeedFor(i)).Layout;
                FacilityLayout y = FacilityGenerator.Generate(more, "pump_annex", SeedFor(i)).Layout;
                Assert.AreEqual(Structure(x, ItemKind.Hazard), Structure(y, ItemKind.Hazard), "seed " + i);
            }
        }

        [Test]
        public void NewRoomArchetypeJoinsTheEcosystemWithoutGeneratorChanges()
        {
            ContentCatalog cat = Cat();
            cat.Rooms.Add(new RoomArchetype
            {
                Id = "pipe_gallery", Roles = RoomRole.Filler | RoomRole.Objective, MinW = 3, MaxW = 4, MinD = 8, MaxD = 14, MinCeilingDm = 40, MaxCeilingDm = 50,
                Tags = new[] { "water", "steam" }, Equipment = new[] { new EquipmentDef { Id = "pipe_rack", W = 1, D = 3, MinCount = 1, MaxCount = 2, ObjectiveCandidate = true } },
            });
            FacilityArchetype f = cat.Facility("pump_annex");
            f.WeightKeys = f.WeightKeys.Concat(new[] { "pipe_gallery" }).ToArray();
            f.Weights = f.Weights.Concat(new[] { 2.0 }).ToArray();
            Assert.AreEqual(0, cat.Validate().Count);
            int seen = 0;
            for (int i = 0; i < 100; i++)
            {
                GenerationResult res = FacilityGenerator.Generate(cat, "pump_annex", SeedFor(i));
                Assert.IsTrue(res.Success);
                Assert.AreEqual(0, LayoutValidator.Validate(res.Layout, cat).Count);
                if (res.Layout.Rooms.Any(r => r.Archetype == "pipe_gallery")) seen++;
            }
            Assert.IsTrue(seen > 50, "pipe_gallery appeared in " + seen + " of 100");
        }

        // ---------------------------------------------------------------- variety

        [Test]
        public void SeedsProduceMeaningfullyDifferentLayouts()
        {
            ContentCatalog cat = Cat();
            foreach (string a in Archetypes)
            {
                var rep = new VarietyReport { Archetype = a };
                for (int i = 0; i < 200; i++) rep.Features.Add(LayoutMetrics.Measure(FacilityGenerator.Generate(cat, a, SeedFor(i)).Layout, cat));
                int shapes = rep.Features.Select(f => f.ShapeSignature).Distinct().Count();
                rep.Diversity(200, out double pair, out double dup, out double nearest);
                // Regression floors measured on pg-0.1.0 and re-checked on pg-0.2.0 (sweep: >99% distinct shapes, mean pair distance about 0.2).
                Assert.IsTrue(shapes >= 190, a + ": only " + shapes + " distinct room-graph shapes in 200");
                Assert.IsTrue(pair > 0.12, a + ": mean pair distance " + pair);
                Assert.IsTrue(dup < 0.02, a + ": near-duplicate share " + dup);
            }
        }

        [Test]
        public void MetricsAreStableForTheSameLayout()
        {
            ContentCatalog cat = Cat();
            FacilityLayout L = FacilityGenerator.Generate(cat, "deep_plant", 77).Layout;
            LayoutFeatures a = LayoutMetrics.Measure(L, cat), b = LayoutMetrics.Measure(Manifest.Parse(Manifest.Serialize(L)), cat);
            Assert.AreEqual(a.ShapeSignature, b.ShapeSignature);
            Assert.AreEqual(a.TopologySignature, b.TopologySignature);
            Assert.AreEqual(a.LayoutHash, b.LayoutHash);
            CollectionAssert.AreEqual(a.Vector(), b.Vector());
        }
    }
}
