using System;
using System.Collections.Generic;
using System.Text;

namespace ContainmentShift.ProcGen
{
    /// <summary>
    /// What the host announces about the authoritative facility. Small and fixed-size apart from short version
    /// strings, so it fits in one replicated variable; the manifest itself is only sent on request.
    /// </summary>
    public struct FacilityTicket
    {
        public string GeneratorVersion;
        public string CatalogVersion;
        public ulong CatalogHash;
        public string Archetype;
        public ulong FacilitySeed;
        public ulong ManifestHash;
        public int ManifestBytes;   // UTF-8 length of the manifest

        public static FacilityTicket From(FacilityLayout layout, string manifest) => new FacilityTicket
        {
            GeneratorVersion = layout.GeneratorVersion, CatalogVersion = layout.CatalogVersion, CatalogHash = layout.CatalogHash,
            Archetype = layout.Archetype, FacilitySeed = layout.FacilitySeed, ManifestHash = Manifest.Hash(manifest),
            ManifestBytes = Encoding.UTF8.GetByteCount(manifest),
        };

        public bool IsSet => !string.IsNullOrEmpty(GeneratorVersion) && ManifestBytes > 0;

        public override string ToString() =>
            $"generator={GeneratorVersion} catalog={CatalogVersion}/{Seeds.Hex(CatalogHash)} archetype={Archetype} seed={Seeds.Hex(FacilitySeed)} manifest={Seeds.Hex(ManifestHash)}/{ManifestBytes}B";
    }

    public enum SyncVerdict
    {
        Match,                 // regenerated locally; hash and length equal the ticket
        NeedManifest,          // compatible, but local regeneration differs or is impossible: ask the host for the manifest
        IncompatibleCatalog,   // different content catalog: refuse to join (items, hazards and loot would not mean the same thing)
        UnknownArchetype,
        Accepted,              // a received manifest passed every check
        TooLarge,
        BadHash,
        Malformed,
        HeaderMismatch,        // manifest header disagrees with the ticket
        InvalidLayout,         // parsed, but fails the independent validator
    }

    /// <summary>
    /// Client-side decisions for joining a procedurally generated session. Host-authoritative: the host's manifest
    /// is the truth; a seed only lets compatible clients skip the download. Dynamic state (doors, props, hazards,
    /// equipment) is never derived from the seed and is synchronised separately by its own host-owned objects.
    /// </summary>
    public static class ManifestSync
    {
        /// <summary>Hard cap on an accepted manifest. The largest of 30,000 swept facilities is far below this.</summary>
        public const int MaxManifestBytes = 256 * 1024;
        public const int ChunkBytes = 1000;

        public static SyncVerdict CheckCompatibility(in FacilityTicket t, ContentCatalog localCatalog)
        {
            if (t.CatalogVersion != localCatalog.Version || t.CatalogHash != localCatalog.Hash()) return SyncVerdict.IncompatibleCatalog;
            if (localCatalog.Facility(t.Archetype) == null) return SyncVerdict.UnknownArchetype;
            if (t.ManifestBytes <= 0 || t.ManifestBytes > MaxManifestBytes) return SyncVerdict.TooLarge;
            return SyncVerdict.Match; // compatible; caller decides whether to regenerate
        }

        /// <summary>Regenerate locally when the generator version matches; otherwise the manifest must be fetched.</summary>
        public static SyncVerdict TryRegenerate(in FacilityTicket t, ContentCatalog localCatalog, string localGeneratorVersion, out FacilityLayout layout, out string manifest)
        {
            layout = null;
            manifest = null;
            SyncVerdict compat = CheckCompatibility(t, localCatalog);
            if (compat != SyncVerdict.Match) return compat;
            if (t.GeneratorVersion != localGeneratorVersion) return SyncVerdict.NeedManifest;
            GenerationResult r = FacilityGenerator.Generate(localCatalog, t.Archetype, t.FacilitySeed);
            if (!r.Success) return SyncVerdict.NeedManifest;
            manifest = Manifest.Serialize(r.Layout);
            if (Manifest.Hash(manifest) != t.ManifestHash || Encoding.UTF8.GetByteCount(manifest) != t.ManifestBytes) { manifest = null; return SyncVerdict.NeedManifest; }
            layout = r.Layout;
            return SyncVerdict.Match;
        }

        /// <summary>Checks a manifest received from the host before anything is built from it.</summary>
        public static SyncVerdict ValidateReceived(in FacilityTicket t, string manifest, ContentCatalog localCatalog, out FacilityLayout layout, out string detail)
        {
            layout = null;
            detail = "";
            if (manifest == null) { detail = "null"; return SyncVerdict.Malformed; }
            int bytes = Encoding.UTF8.GetByteCount(manifest);
            if (bytes > MaxManifestBytes) { detail = bytes + " bytes"; return SyncVerdict.TooLarge; }
            if (bytes != t.ManifestBytes || Manifest.Hash(manifest) != t.ManifestHash)
            {
                detail = $"got {Seeds.Hex(Manifest.Hash(manifest))}/{bytes}B";
                return SyncVerdict.BadHash;
            }
            FacilityLayout parsed;
            try { parsed = Manifest.Parse(manifest); }
            catch (Exception e) when (e is FormatException || e is OverflowException || e is ArgumentException) { detail = e.Message; return SyncVerdict.Malformed; }
            if (parsed.CatalogVersion != t.CatalogVersion || parsed.CatalogHash != t.CatalogHash || parsed.Archetype != t.Archetype ||
                parsed.FacilitySeed != t.FacilitySeed || parsed.GeneratorVersion != t.GeneratorVersion)
            {
                detail = "header differs from ticket";
                return SyncVerdict.HeaderMismatch;
            }
            if (parsed.CatalogHash != localCatalog.Hash()) { detail = "catalog"; return SyncVerdict.IncompatibleCatalog; }
            List<string> errors;
            try { errors = LayoutValidator.Validate(parsed, localCatalog); }
            catch (Exception e) { errors = new List<string> { "validator threw " + e.GetType().Name }; }
            if (errors.Count > 0) { detail = string.Join("; ", errors.GetRange(0, Math.Min(3, errors.Count))); return SyncVerdict.InvalidLayout; }
            layout = parsed;
            return SyncVerdict.Accepted;
        }

        public static List<byte[]> Chunk(string manifest, int chunkBytes = ChunkBytes)
        {
            byte[] all = Encoding.UTF8.GetBytes(manifest);
            var chunks = new List<byte[]>();
            for (int i = 0; i < all.Length; i += chunkBytes)
            {
                var c = new byte[Math.Min(chunkBytes, all.Length - i)];
                Buffer.BlockCopy(all, i, c, 0, c.Length);
                chunks.Add(c);
            }
            return chunks;
        }
    }

    /// <summary>Bounded reassembly of manifest chunks; rejects out-of-range indices, oversize data and inconsistent totals.</summary>
    public sealed class ManifestAssembler
    {
        private readonly byte[][] parts;
        private readonly int expectedBytes;
        private int received, receivedBytes;

        public ManifestAssembler(int expectedBytes, int chunkCount)
        {
            if (expectedBytes <= 0 || expectedBytes > ManifestSync.MaxManifestBytes) throw new ArgumentOutOfRangeException(nameof(expectedBytes));
            if (chunkCount <= 0 || chunkCount > expectedBytes) throw new ArgumentOutOfRangeException(nameof(chunkCount)); // every chunk carries at least one byte
            parts = new byte[chunkCount][];
            this.expectedBytes = expectedBytes;
        }

        public bool Complete => received == parts.Length;
        public string Error { get; private set; }

        /// <summary>Returns false and records an error for anything outside the declared bounds. Duplicates are ignored.</summary>
        public bool Add(int index, byte[] data)
        {
            if (Error != null) return false;
            if (index < 0 || index >= parts.Length) { Error = "chunk index " + index + " outside 0.." + (parts.Length - 1); return false; }
            if (data == null || data.Length == 0 || data.Length > ManifestSync.ChunkBytes) { Error = "chunk size " + (data?.Length ?? 0); return false; }
            if (parts[index] != null) return true;
            if (receivedBytes + data.Length > expectedBytes) { Error = "more bytes than declared"; return false; }
            parts[index] = data;
            received++;
            receivedBytes += data.Length;
            return true;
        }

        public string Result()
        {
            if (!Complete) return null;
            if (receivedBytes != expectedBytes) { Error = $"received {receivedBytes} of {expectedBytes} bytes"; return null; }
            var all = new byte[receivedBytes];
            int at = 0;
            foreach (byte[] p in parts) { Buffer.BlockCopy(p, 0, all, at, p.Length); at += p.Length; }
            try { return new UTF8Encoding(false, true).GetString(all); }
            catch (ArgumentException) { Error = "not UTF-8"; return null; }
        }
    }
}
