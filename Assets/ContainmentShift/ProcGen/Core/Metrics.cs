using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;

namespace ContainmentShift.ProcGen
{
    /// <summary>Measured properties of one layout. Used to judge whether seeds produce meaningfully different facilities.</summary>
    public sealed class LayoutFeatures
    {
        public int Rooms, Corridors, Floors, Loops, DeadEnds, CriticalPath, Diameter, Routes, Landmarks, Hazards, LootItems, LootValue, Enemies, Objectives;
        public int Columns, Partitions, Platforms, Windows;
        public double MeanDegree, ObjectiveDepth, FootprintArea, Aspect, MeanCeilingM;
        public double[] ArchetypeShare;   // per catalog room archetype, share of rooms
        public ulong ShapeSignature;      // topology only (Weisfeiler-Lehman on the unlabeled room graph)
        public ulong TopologySignature;   // topology with room types and roles
        public ulong GeometrySignature;   // multiset of room types and sizes, ignoring position
        public ulong LayoutHash;          // the whole manifest

        /// <summary>Numeric vector for distance comparisons (unnormalised).</summary>
        public double[] Vector()
        {
            var v = new List<double> { Rooms, Corridors, Floors, Loops, DeadEnds, CriticalPath, Diameter, Math.Min(Routes, 8), Landmarks, Hazards, LootItems,
                Enemies, Objectives, Columns, Partitions, Platforms, Windows, MeanDegree, ObjectiveDepth, FootprintArea, Aspect, MeanCeilingM };
            foreach (double s in ArchetypeShare) v.Add(s * 10);
            return v.ToArray();
        }
    }

    public static class LayoutMetrics
    {
        public static LayoutFeatures Measure(FacilityLayout L, ContentCatalog cat)
        {
            var f = new LayoutFeatures();
            int n = L.Rooms.Count;
            List<int>[] adj = FacilityGenerator.Adjacency(L);
            int edges = 0;
            foreach (List<int> a in adj) edges += a.Count;
            edges /= 2;
            f.Rooms = n;
            f.Corridors = L.Rooms.Count(r => r.Role == RoomRole.Corridor);
            f.Floors = L.FloorCount;
            f.Loops = edges - n + 1;
            f.MeanDegree = n == 0 ? 0 : 2.0 * edges / n;
            f.DeadEnds = L.Rooms.Count(r => adj[r.Id].Count == 1 && r.Role != RoomRole.Entry && r.Role != RoomRole.Extraction);
            int[] dist = FacilityGenerator.Distances(L, L.Entry);
            f.CriticalPath = L.Extraction >= 0 ? dist[L.Extraction] : -1;
            f.Diameter = 0;
            for (int i = 0; i < n; i++) f.Diameter = Math.Max(f.Diameter, FacilityGenerator.Distances(L, i).Max());
            f.Routes = CountRoutes(adj, L.Entry, L.Extraction, 32);
            f.Landmarks = L.Rooms.Count(r => r.Role == RoomRole.Landmark);
            f.Objectives = L.ObjectiveRooms.Count;
            f.ObjectiveDepth = L.ObjectiveRooms.Count == 0 ? 0 : L.ObjectiveRooms.Average(o => (double)dist[o]);
            f.Hazards = L.Items.Count(i => i.Kind == ItemKind.Hazard);
            f.LootItems = L.Items.Count(i => i.Kind == ItemKind.Loot);
            f.LootValue = L.Items.Where(i => i.Kind == ItemKind.Loot).Sum(i => i.Value);
            f.Enemies = L.Items.Count(i => i.Kind == ItemKind.EnemySpawn);
            f.Windows = L.Connections.Count(c => c.Kind == ConnectionKind.Window);
            f.Columns = L.Rooms.Count(r => Array.IndexOf(r.Cells, Cell.Column) >= 0);
            f.Partitions = L.Rooms.Count(r => Array.IndexOf(r.Cells, Cell.Partition) >= 0);
            f.Platforms = L.Rooms.Count(r => r.PlatformSide >= 0);
            f.MeanCeilingM = L.Rooms.Average(r => r.CeilingDm / 10.0);
            int minX = L.Rooms.Min(r => r.Rect.X), maxX = L.Rooms.Max(r => r.Rect.MaxX), minZ = L.Rooms.Min(r => r.Rect.Z), maxZ = L.Rooms.Max(r => r.Rect.MaxZ);
            f.FootprintArea = (double)(maxX - minX) * (maxZ - minZ);
            f.Aspect = Math.Max(maxX - minX, maxZ - minZ) / (double)Math.Max(1, Math.Min(maxX - minX, maxZ - minZ));
            f.ArchetypeShare = new double[cat.Rooms.Count];
            foreach (Room r in L.Rooms) f.ArchetypeShare[cat.Rooms.FindIndex(a => a.Id == r.Archetype)] += 1.0 / n;

            f.ShapeSignature = Wl(L, adj, r => 1UL);
            f.TopologySignature = Wl(L, adj, r => Seeds.Fnv1a64(r.Archetype + "|" + (int)r.Role));
            f.GeometrySignature = Seeds.Fnv1a64(string.Join(";", L.Rooms.Select(r => r.Archetype + ":" + Math.Min(r.Rect.W, r.Rect.D) + "x" + Math.Max(r.Rect.W, r.Rect.D) + "@" + r.Floor).OrderBy(s => s, StringComparer.Ordinal)));
            f.LayoutHash = Manifest.Hash(L);
            return f;
        }

        /// <summary>Weisfeiler-Lehman graph hash (3 rounds). Equal for isomorphic graphs; different hashes prove different graphs.</summary>
        private static ulong Wl(FacilityLayout L, List<int>[] adj, Func<Room, ulong> label)
        {
            int n = L.Rooms.Count;
            var h = new ulong[n];
            for (int i = 0; i < n; i++) h[i] = Seeds.Mix64(label(L.Rooms[i]) ^ (L.Rooms[i].Id == L.Entry ? 0xE1UL : 0));
            for (int round = 0; round < 3; round++)
            {
                var next = new ulong[n];
                for (int i = 0; i < n; i++)
                {
                    ulong[] nb = adj[i].Select(j => h[j]).OrderBy(x => x).ToArray();
                    ulong acc = Seeds.Mix64(h[i] + 0x51UL);
                    foreach (ulong x in nb) acc = Seeds.Mix64(acc ^ x);
                    next[i] = acc;
                }
                h = next;
            }
            ulong total = 0x9E37UL;
            foreach (ulong x in h.OrderBy(x => x)) total = Seeds.Mix64(total ^ x);
            return total;
        }

        /// <summary>Simple paths between two rooms, capped. More than one means players can choose a route.</summary>
        public static int CountRoutes(List<int>[] adj, int from, int to, int cap)
        {
            if (from < 0 || to < 0) return 0;
            int count = 0, steps = 0;
            var onPath = new bool[adj.Length];
            void Dfs(int c)
            {
                if (count >= cap || ++steps > 200000) return;
                if (c == to) { count++; return; }
                onPath[c] = true;
                foreach (int nb in adj[c]) if (!onPath[nb]) Dfs(nb);
                onPath[c] = false;
            }
            Dfs(from);
            return count;
        }
    }

    /// <summary>Aggregates features over many seeds into a variety and performance report.</summary>
    public sealed class VarietyReport
    {
        public string Archetype;
        public int Seeds, Succeeded, FallbackUsed, Failed;
        public List<string> FailingSeeds = new List<string>();
        public List<double> Millis = new List<double>();
        public List<int> Attempts = new List<int>();
        public List<LayoutFeatures> Features = new List<LayoutFeatures>();

        private static double Entropy(IEnumerable<ulong> keys)
        {
            var counts = keys.GroupBy(k => k).Select(g => (double)g.Count()).ToArray();
            double total = counts.Sum(), h = 0;
            foreach (double c in counts) { double p = c / total; h -= p * Math.Log(p, 2); }
            return h;
        }

        private static double Pct(List<double> v, double p)
        {
            if (v.Count == 0) return 0;
            var s = v.OrderBy(x => x).ToList();
            return s[Math.Min(s.Count - 1, (int)(s.Count * p))];
        }

        /// <summary>Mean normalised L1 distance between random pairs, and the share of layouts whose nearest neighbour (in a sample) is nearly identical.</summary>
        public void Diversity(int sample, out double meanPair, out double nearDuplicateShare, out double medianNearest)
        {
            meanPair = nearDuplicateShare = medianNearest = 0;
            if (Features.Count < 2) return;
            double[][] v = Features.Select(f => f.Vector()).ToArray();
            int dims = v[0].Length;
            var lo = new double[dims]; var span = new double[dims];
            for (int d = 0; d < dims; d++)
            {
                double mn = v.Min(x => x[d]), mx = v.Max(x => x[d]);
                lo[d] = mn; span[d] = mx - mn > 1e-9 ? mx - mn : 1;
            }
            double Dist(double[] a, double[] b) { double s = 0; for (int d = 0; d < dims; d++) s += Math.Abs(a[d] - b[d]) / span[d]; return s / dims; }
            var rng = new Rng(0xD1CEUL);
            double sum = 0; int pairs = 2000;
            for (int k = 0; k < pairs; k++) sum += Dist(v[rng.Range(0, v.Length)], v[rng.Range(0, v.Length)]);
            meanPair = sum / pairs;
            int m = Math.Min(sample, v.Length);
            var nearest = new List<double>();
            for (int i = 0; i < m; i++)
            {
                double best = double.MaxValue;
                for (int j = 0; j < m; j++) if (i != j) best = Math.Min(best, Dist(v[i], v[j]));
                nearest.Add(best);
            }
            nearDuplicateShare = nearest.Count(x => x < 0.01) / (double)m;
            medianNearest = Pct(nearest, 0.5);
        }

        public string ToMarkdown()
        {
            var inv = CultureInfo.InvariantCulture;
            string F(double x) => x.ToString("0.###", inv);
            var sb = new StringBuilder();
            sb.Append("### ").Append(Archetype).Append('\n');
            sb.Append("- seeds: ").Append(Seeds).Append(", valid: ").Append(Succeeded).Append(", via fallback: ").Append(FallbackUsed).Append(", failed: ").Append(Failed).Append('\n');
            if (FailingSeeds.Count > 0) sb.Append("- failing seeds (first 10): ").Append(string.Join(", ", FailingSeeds.Take(10))).Append('\n');
            sb.Append("- generation time ms: p50 ").Append(F(Pct(Millis, 0.5))).Append(", p95 ").Append(F(Pct(Millis, 0.95))).Append(", max ").Append(F(Millis.Count == 0 ? 0 : Millis.Max())).Append('\n');
            sb.Append("- attempts: mean ").Append(F(Attempts.Count == 0 ? 0 : Attempts.Average())).Append(", max ").Append(Attempts.Count == 0 ? 0 : Attempts.Max()).Append('\n');
            if (Features.Count == 0) return sb.ToString();
            int n = Features.Count;
            sb.Append("- distinct manifests: ").Append(Features.Select(f => f.LayoutHash).Distinct().Count()).Append(" / ").Append(n).Append('\n');
            sb.Append("- distinct room-graph shapes: ").Append(Features.Select(f => f.ShapeSignature).Distinct().Count())
              .Append(" (entropy ").Append(F(Entropy(Features.Select(f => f.ShapeSignature)))).Append(" bits; max possible ").Append(F(Math.Log(n, 2))).Append(")\n");
            sb.Append("- distinct typed topologies: ").Append(Features.Select(f => f.TopologySignature).Distinct().Count())
              .Append(" (entropy ").Append(F(Entropy(Features.Select(f => f.TopologySignature)))).Append(" bits)\n");
            sb.Append("- distinct room-size multisets: ").Append(Features.Select(f => f.GeometrySignature).Distinct().Count()).Append('\n');
            int maxRepeat = Features.GroupBy(f => f.ShapeSignature).Max(g => g.Count());
            sb.Append("- most repeated room-graph shape: ").Append(maxRepeat).Append(" layouts (").Append(F(100.0 * maxRepeat / n)).Append("%)\n");
            Diversity(600, out double pair, out double dup, out double nn);
            sb.Append("- feature distance (normalised L1, 0..1): mean pair ").Append(F(pair)).Append(", median nearest neighbour in 600 ").Append(F(nn))
              .Append(", near-duplicates (<0.01) ").Append(F(100 * dup)).Append("%\n");
            sb.Append("- route choice: ").Append(F(100.0 * Features.Count(f => f.Routes >= 2) / n)).Append("% have 2+ entry-to-extraction routes; ")
              .Append(F(100.0 * Features.Count(f => f.Routes >= 4) / n)).Append("% have 4+\n");
            sb.Append("\n| feature | min | mean | max |\n|---|---|---|---|\n");
            void Row(string name, Func<LayoutFeatures, double> sel)
            {
                sb.Append("| ").Append(name).Append(" | ").Append(F(Features.Min(sel))).Append(" | ").Append(F(Features.Average(sel))).Append(" | ").Append(F(Features.Max(sel))).Append(" |\n");
            }
            Row("rooms", f => f.Rooms); Row("corridors", f => f.Corridors); Row("floors", f => f.Floors); Row("loops", f => f.Loops);
            Row("dead ends", f => f.DeadEnds); Row("critical path (rooms)", f => f.CriticalPath); Row("diameter", f => f.Diameter);
            Row("routes (cap 32)", f => f.Routes); Row("landmarks", f => f.Landmarks); Row("objectives", f => f.Objectives);
            Row("objective depth", f => f.ObjectiveDepth); Row("hazards", f => f.Hazards); Row("loot items", f => f.LootItems);
            Row("enemies", f => f.Enemies); Row("windows", f => f.Windows); Row("rooms with columns", f => f.Columns);
            Row("rooms with partitions", f => f.Partitions); Row("footprint m2", f => f.FootprintArea); Row("mean ceiling m", f => f.MeanCeilingM);
            return sb.ToString();
        }
    }
}
