using System.Text;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    /// <summary>Engine-free tests of the join protocol: compatibility, regeneration, fetch validation and chunk reassembly.</summary>
    public class ManifestSyncTests
    {
        private static ContentCatalog Cat() => DefaultCatalog.Create();

        private static (FacilityTicket ticket, string manifest) Host(string archetype = "pump_annex", ulong seed = 0x1234ABCDUL)
        {
            GenerationResult r = FacilityGenerator.Generate(Cat(), archetype, seed);
            Assert.IsTrue(r.Success);
            string m = Manifest.Serialize(r.Layout);
            return (FacilityTicket.From(r.Layout, m), m);
        }

        [Test]
        public void CompatibleClientRegeneratesIdenticalManifest()
        {
            foreach (string a in new[] { "pump_annex", "research_wing", "deep_plant" })
            {
                var (t, m) = Host(a);
                Assert.AreEqual(SyncVerdict.Match, ManifestSync.TryRegenerate(t, Cat(), FacilityGenerator.Version, out FacilityLayout l, out string local));
                Assert.AreEqual(m, local);
                Assert.IsNotNull(l);
            }
        }

        [Test]
        public void GeneratorVersionMismatchRequestsManifestInsteadOfGuessing()
        {
            var (t, _) = Host();
            Assert.AreEqual(SyncVerdict.NeedManifest, ManifestSync.TryRegenerate(t, Cat(), "pg-9.9.9", out FacilityLayout l, out _));
            Assert.IsNull(l);
        }

        [Test]
        public void DivergentRegenerationRequestsManifest()
        {
            var (t, _) = Host();
            t.ManifestHash ^= 1; // as if this client's generator produced something else for the same seed
            Assert.AreEqual(SyncVerdict.NeedManifest, ManifestSync.TryRegenerate(t, Cat(), FacilityGenerator.Version, out _, out _));
        }

        [Test]
        public void IncompatibleCatalogIsRefused()
        {
            var (t, m) = Host();
            ContentCatalog other = Cat();
            other.Version = "content-9.9.9";
            Assert.AreEqual(SyncVerdict.IncompatibleCatalog, ManifestSync.CheckCompatibility(t, other));
            Assert.AreEqual(SyncVerdict.IncompatibleCatalog, ManifestSync.TryRegenerate(t, other, FacilityGenerator.Version, out _, out _));
            t.Archetype = "no_such_facility";
            Assert.AreEqual(SyncVerdict.UnknownArchetype, ManifestSync.CheckCompatibility(t, Cat()));
        }

        [Test]
        public void ReceivedManifestIsAcceptedOnlyWhenEverythingMatches()
        {
            var (t, m) = Host("research_wing");
            Assert.AreEqual(SyncVerdict.Accepted, ManifestSync.ValidateReceived(t, m, Cat(), out FacilityLayout l, out _));
            Assert.AreEqual(m, Manifest.Serialize(l));
        }

        [Test]
        public void CorruptedTruncatedOversizedAndForeignManifestsAreRejected()
        {
            var (t, m) = Host();
            string flipped = m.Replace("room 1 ", "room 7 ");
            Assert.AreEqual(SyncVerdict.BadHash, ManifestSync.ValidateReceived(t, flipped, Cat(), out _, out _));
            Assert.AreEqual(SyncVerdict.BadHash, ManifestSync.ValidateReceived(t, m.Substring(0, m.Length / 2), Cat(), out _, out _));
            Assert.AreEqual(SyncVerdict.TooLarge, ManifestSync.ValidateReceived(t, new string('x', ManifestSync.MaxManifestBytes + 1), Cat(), out _, out _));
            Assert.AreEqual(SyncVerdict.Malformed, ManifestSync.ValidateReceived(t, null, Cat(), out _, out _));

            // A well-formed manifest of another facility, announced honestly, still does not match this ticket's header.
            var (t2, m2) = Host("deep_plant", 99);
            var forged = t; forged.ManifestHash = t2.ManifestHash; forged.ManifestBytes = t2.ManifestBytes;
            Assert.AreEqual(SyncVerdict.HeaderMismatch, ManifestSync.ValidateReceived(forged, m2, Cat(), out _, out _));

            // Garbage whose hash and length are announced: parses fail safely.
            string garbage = "CSPG 1\nroom x y\nend\n";
            var g = t; g.ManifestHash = Manifest.Hash(garbage); g.ManifestBytes = Encoding.UTF8.GetByteCount(garbage);
            Assert.AreEqual(SyncVerdict.Malformed, ManifestSync.ValidateReceived(g, garbage, Cat(), out _, out _));
        }

        [Test]
        public void ParsedButInvalidLayoutIsRejected()
        {
            var (t, m) = Host();
            FacilityLayout l = Manifest.Parse(m);
            l.Extraction = -1; // structurally valid text, invalid facility
            string bad = Manifest.Serialize(l);
            var bt = t; bt.ManifestHash = Manifest.Hash(bad); bt.ManifestBytes = Encoding.UTF8.GetByteCount(bad);
            Assert.AreEqual(SyncVerdict.InvalidLayout, ManifestSync.ValidateReceived(bt, bad, Cat(), out _, out string why));
            Assert.IsNotEmpty(why);
        }

        [Test]
        public void ChunksReassembleInAnyOrderAndRejectOutOfBounds()
        {
            var (t, m) = Host("deep_plant");
            var chunks = ManifestSync.Chunk(m);
            Assert.Greater(chunks.Count, 1);
            var asm = new ManifestAssembler(t.ManifestBytes, chunks.Count);
            for (int i = chunks.Count - 1; i >= 0; i--) Assert.IsTrue(asm.Add(i, chunks[i]));
            Assert.IsTrue(asm.Add(0, chunks[0]), "duplicates are ignored");
            Assert.AreEqual(m, asm.Result());

            var bad = new ManifestAssembler(t.ManifestBytes, chunks.Count);
            Assert.IsFalse(bad.Add(chunks.Count, chunks[0]));
            Assert.IsNotNull(bad.Error);
            var big = new ManifestAssembler(10, 1);
            Assert.IsFalse(big.Add(0, new byte[11]));
            Assert.Throws<System.ArgumentOutOfRangeException>(() => new ManifestAssembler(ManifestSync.MaxManifestBytes + 1, 1));
            Assert.Throws<System.ArgumentOutOfRangeException>(() => new ManifestAssembler(100, 101));
            var invalidUtf8 = new ManifestAssembler(2, 1);
            invalidUtf8.Add(0, new byte[] { 0xC3, 0x28 });
            Assert.IsNull(invalidUtf8.Result());
        }

        [Test]
        public void LargestSweptManifestFitsWellUnderTheCap()
        {
            int largest = 0;
            foreach (string a in new[] { "pump_annex", "research_wing", "deep_plant" })
                for (int i = 0; i < 200; i++)
                {
                    GenerationResult r = FacilityGenerator.Generate(Cat(), a, SeedTree.Facility(SeedTree.Region(3, i, 0), (ulong)i));
                    if (r.Success) largest = System.Math.Max(largest, Encoding.UTF8.GetByteCount(Manifest.Serialize(r.Layout)));
                }
            Assert.Less(largest * 4, ManifestSync.MaxManifestBytes, "largest " + largest + " bytes");
            System.Console.WriteLine("largest manifest of 600: " + largest + " bytes");
        }
    }
}
