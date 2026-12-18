using System;
using System.Text;

namespace ContainmentShift.ProcGen
{
    /// <summary>
    /// Stable, platform-independent hashing and seed derivation. Never use string.GetHashCode,
    /// System.Random or UnityEngine.Random for generation: they differ between runtimes and are global state.
    ///
    /// Derivation spec (generator version pg-0.1):
    ///   LabelHash(label) = FNV-1a 64 over the UTF-8 bytes of label
    ///                      (offset 0xcbf29ce484222325, prime 0x100000001b3)
    ///   Derive(parent, label, index) = Mix64(parent ^ Mix64(LabelHash(label) + Mix64(index ^ 0x9E3779B97F4A7C15)))
    ///   Mix64 = SplitMix64 finaliser: z ^= z >> 30; z *= 0xBF58476D1CE4E5B9; z ^= z >> 27; z *= 0x94D049BB133111EB; z ^= z >> 31
    /// A child seed depends only on its parent, its own label and its own index. Adding a sibling with a
    /// different label or index therefore never changes an existing child.
    /// </summary>
    public static class Seeds
    {
        public const ulong FnvOffset = 0xcbf29ce484222325UL;
        public const ulong FnvPrime = 0x100000001b3UL;

        public static ulong Mix64(ulong z)
        {
            unchecked
            {
                z ^= z >> 30; z *= 0xBF58476D1CE4E5B9UL;
                z ^= z >> 27; z *= 0x94D049BB133111EBUL;
                z ^= z >> 31;
                return z;
            }
        }

        public static ulong Fnv1a64(byte[] bytes)
        {
            ulong h = FnvOffset;
            unchecked
            {
                foreach (byte b in bytes) { h ^= b; h *= FnvPrime; }
            }
            return h;
        }

        public static ulong Fnv1a64(string text) => Fnv1a64(Encoding.UTF8.GetBytes(text ?? string.Empty));

        public static ulong LabelHash(string label) => Fnv1a64(label);

        public static ulong Derive(ulong parent, string label, ulong index = 0)
        {
            unchecked { return Mix64(parent ^ Mix64(LabelHash(label) + Mix64(index ^ 0x9E3779B97F4A7C15UL))); }
        }

        /// <summary>Signed grid coordinate pair packed into one index (zig-zag, 32 bits each). Used for coordinate-based regions.</summary>
        public static ulong PackCoord(int x, int z)
        {
            uint zx = (uint)((x << 1) ^ (x >> 31));
            uint zz = (uint)((z << 1) ^ (z >> 31));
            return ((ulong)zx << 32) | zz;
        }

        /// <summary>Parses "1234", "0x1F", or any other text (hashed) into a 64-bit master seed.</summary>
        public static ulong ParseMasterSeed(string text)
        {
            text = (text ?? string.Empty).Trim();
            if (text.StartsWith("0x", StringComparison.OrdinalIgnoreCase) &&
                ulong.TryParse(text.Substring(2), System.Globalization.NumberStyles.HexNumber, System.Globalization.CultureInfo.InvariantCulture, out ulong hex))
                return hex;
            if (ulong.TryParse(text, System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out ulong dec))
                return dec;
            return Mix64(Fnv1a64(text));
        }

        public static string Hex(ulong v) => "0x" + v.ToString("X16", System.Globalization.CultureInfo.InvariantCulture);
    }

    /// <summary>
    /// The seed hierarchy. Each level is a pure function of its parent, so any node (a region, one room, one
    /// object) can be regenerated alone without generating the rest of the world.
    /// world → campaign → region(x,z) → facility(i) → { layout(attempt) | floor(f) → room(id) → object(i) | streams }
    /// </summary>
    public static class SeedTree
    {
        public static ulong Campaign(ulong world, ulong index) => Seeds.Derive(world, "campaign", index);
        public static ulong Region(ulong world, int x, int z) => Seeds.Derive(world, "region", Seeds.PackCoord(x, z));
        public static ulong Facility(ulong region, ulong index) => Seeds.Derive(region, "facility", index);
        public static ulong Floor(ulong facility, int floor) => Seeds.Derive(facility, "floor", unchecked((ulong)(long)floor));
        public static ulong Room(ulong facility, int roomId) => Seeds.Derive(facility, "room", (ulong)roomId);
        public static ulong Object(ulong room, int objectIndex) => Seeds.Derive(room, "object", (ulong)objectIndex);

        // Independent streams per subsystem. Changing one subsystem's content never rerolls another.
        public static ulong Topology(ulong facility, int attempt) => Seeds.Derive(facility, "topology", (ulong)attempt);
        public static ulong Layout(ulong facility, int attempt) => Seeds.Derive(facility, "layout", (ulong)attempt);
        public static ulong Environment(ulong facility) => Seeds.Derive(facility, "environment");
        public static ulong Encounters(ulong facility) => Seeds.Derive(facility, "encounters");
        public static ulong Objectives(ulong facility) => Seeds.Derive(facility, "objectives");
        public static ulong Loot(ulong facility) => Seeds.Derive(facility, "loot");
        public static ulong Hazards(ulong facility) => Seeds.Derive(facility, "hazards");
        public static ulong Events(ulong facility) => Seeds.Derive(facility, "events");
    }

    /// <summary>
    /// xoshiro256** (Blackman and Vigna, public domain reference algorithm), seeded through SplitMix64.
    /// Deterministic on every platform; no global state. Bounded integers use Lemire's unbiased method.
    /// </summary>
    public sealed class Rng
    {
        private ulong s0, s1, s2, s3;

        public Rng(ulong seed)
        {
            ulong x = seed;
            s0 = Next(ref x); s1 = Next(ref x); s2 = Next(ref x); s3 = Next(ref x);
            if ((s0 | s1 | s2 | s3) == 0) s0 = 1;
        }

        private static ulong Next(ref ulong x)
        {
            unchecked { x += 0x9E3779B97F4A7C15UL; return Seeds.Mix64(x); }
        }

        private static ulong Rotl(ulong v, int k) => (v << k) | (v >> (64 - k));

        public ulong NextULong()
        {
            unchecked
            {
                ulong result = Rotl(s1 * 5, 7) * 9;
                ulong t = s1 << 17;
                s2 ^= s0; s3 ^= s1; s1 ^= s2; s0 ^= s3;
                s2 ^= t; s3 = Rotl(s3, 45);
                return result;
            }
        }

        public uint NextUInt() => (uint)(NextULong() >> 32);

        /// <summary>Uniform integer in [minInclusive, maxExclusive). Returns minInclusive when the range is empty.</summary>
        public int Range(int minInclusive, int maxExclusive)
        {
            if (maxExclusive <= minInclusive) return minInclusive;
            uint range = (uint)(maxExclusive - minInclusive);
            ulong m = (ulong)NextUInt() * range;
            uint l = (uint)m;
            if (l < range)
            {
                uint threshold = (uint)(-(int)range) % range;
                while (l < threshold) { m = (ulong)NextUInt() * range; l = (uint)m; }
            }
            return minInclusive + (int)(m >> 32);
        }

        /// <summary>Uniform integer in [min, max] inclusive.</summary>
        public int RangeInclusive(int min, int max) => Range(min, max + 1);

        public double NextDouble() => (NextULong() >> 11) * (1.0 / (1UL << 53));

        public bool Chance(double p) => p > 0 && NextDouble() < p;

        public void Shuffle<T>(T[] items)
        {
            for (int i = items.Length - 1; i > 0; i--)
            {
                int j = Range(0, i + 1);
                T tmp = items[i]; items[i] = items[j]; items[j] = tmp;
            }
        }

        /// <summary>Index chosen in proportion to weights; -1 when all weights are zero or negative.</summary>
        public int Weighted(double[] weights)
        {
            double total = 0;
            foreach (double w in weights) if (w > 0) total += w;
            if (total <= 0) return -1;
            double r = NextDouble() * total;
            for (int i = 0; i < weights.Length; i++)
            {
                if (weights[i] <= 0) continue;
                r -= weights[i];
                if (r < 0) return i;
            }
            for (int i = weights.Length - 1; i >= 0; i--) if (weights[i] > 0) return i;
            return -1;
        }
    }
}
