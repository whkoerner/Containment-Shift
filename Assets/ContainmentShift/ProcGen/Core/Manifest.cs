using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace ContainmentShift.ProcGen
{
    /// <summary>
    /// Canonical text manifest of a facility (format "CSPG 1"). The host's manifest is authoritative: clients may
    /// regenerate from the seed as an optimisation, but must compare <see cref="Hash"/> and fall back to the manifest
    /// on any mismatch. Serialize(Parse(text)) == text for every valid manifest.
    ///
    /// The hash is FNV-1a 64 over the UTF-8 manifest. It detects accidental divergence; it is not a security
    /// check, and a collision is possible in principle, so mismatches compare length too.
    /// </summary>
    public static class Manifest
    {
        public const string Magic = "CSPG 1";
        private static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

        public static string Serialize(FacilityLayout L)
        {
            var sb = new StringBuilder();
            sb.Append(Magic).Append('\n');
            sb.Append("generator ").Append(L.GeneratorVersion).Append('\n');
            sb.Append("catalog ").Append(L.CatalogVersion).Append(' ').Append(Seeds.Hex(L.CatalogHash)).Append('\n');
            sb.Append("archetype ").Append(L.Archetype).Append('\n');
            sb.Append("seed ").Append(Seeds.Hex(L.FacilitySeed)).Append('\n');
            sb.Append("attempt ").Append(I(L.Attempt)).Append(" fallback ").Append(L.Fallback ? '1' : '0').Append('\n');
            sb.Append("floors ").Append(I(L.FloorCount)).Append(' ').Append(I(L.FloorDirection)).Append(' ').Append(I(L.FloorHeightM)).Append('\n');
            sb.Append("stats ").Append(I(L.PrunedRooms)).Append(' ').Append(I(L.CorridorsInserted)).Append('\n');
            sb.Append("entry ").Append(I(L.Entry)).Append(" extraction ").Append(I(L.Extraction)).Append('\n');
            sb.Append("objectives");
            foreach (int o in L.ObjectiveRooms) sb.Append(' ').Append(I(o));
            sb.Append('\n');
            foreach (Room r in L.Rooms)
            {
                sb.Append("room ").Append(I(r.Id)).Append(' ').Append(I(r.Floor)).Append(' ').Append(r.Archetype).Append(' ').Append(I((int)r.Role)).Append(' ')
                  .Append(I(r.Rect.X)).Append(' ').Append(I(r.Rect.Z)).Append(' ').Append(I(r.Rect.W)).Append(' ').Append(I(r.Rect.D)).Append(' ')
                  .Append(I(r.CeilingDm)).Append(' ').Append(I(r.StairPartner)).Append(' ').Append(I(r.TreeDepth)).Append(' ').Append(I(r.PlatformSide)).Append(' ')
                  .Append(Rle(r.Cells)).Append('\n');
            }
            foreach (Connection c in L.Connections)
                sb.Append("conn ").Append(I(c.A)).Append(' ').Append(I(c.B)).Append(' ').Append(I((int)c.Kind)).Append(' ').Append(c.AlongZ ? '1' : '0').Append(' ')
                  .Append(I(c.Line)).Append(' ').Append(I(c.Start)).Append(' ').Append(I(c.Width)).Append('\n');
            foreach (PlacedItem it in L.Items)
                sb.Append("item ").Append(I((int)it.Kind)).Append(' ').Append(it.DefId).Append(' ').Append(I(it.Room)).Append(' ')
                  .Append(I(it.X)).Append(' ').Append(I(it.Z)).Append(' ').Append(I(it.W)).Append(' ').Append(I(it.D)).Append(' ')
                  .Append(I(it.AccessX)).Append(' ').Append(I(it.AccessZ)).Append(' ').Append(I(it.Value)).Append(' ').Append(I(it.Parent)).Append('\n');
            foreach (KeyValuePair<string, string> kv in L.Environment)
                sb.Append("env ").Append(kv.Key).Append(' ').Append(kv.Value).Append('\n');
            sb.Append("end\n");
            return sb.ToString();
        }

        public static ulong Hash(string manifest) => Seeds.Fnv1a64(manifest);
        public static ulong Hash(FacilityLayout layout) => Hash(Serialize(layout));

        public static FacilityLayout Parse(string text)
        {
            string[] lines = text.Replace("\r\n", "\n").Split('\n');
            if (lines.Length < 2 || lines[0] != Magic) throw new FormatException("not a " + Magic + " manifest");
            var L = new FacilityLayout();
            bool ended = false;
            for (int li = 1; li < lines.Length; li++)
            {
                string line = lines[li];
                if (line.Length == 0) continue;
                if (ended) throw new FormatException("content after end at line " + (li + 1));
                string[] p = line.Split(' ');
                try
                {
                    switch (p[0])
                    {
                        case "generator": L.GeneratorVersion = p[1]; break;
                        case "catalog": L.CatalogVersion = p[1]; L.CatalogHash = Hex(p[2]); break;
                        case "archetype": L.Archetype = p[1]; break;
                        case "seed": L.FacilitySeed = Hex(p[1]); break;
                        case "attempt": L.Attempt = Int(p[1]); L.Fallback = p[3] == "1"; break;
                        case "floors": L.FloorCount = Int(p[1]); L.FloorDirection = Int(p[2]); L.FloorHeightM = Int(p[3]); break;
                        case "stats": L.PrunedRooms = Int(p[1]); L.CorridorsInserted = Int(p[2]); break;
                        case "entry": L.Entry = Int(p[1]); L.Extraction = Int(p[3]); break;
                        case "objectives": for (int i = 1; i < p.Length; i++) L.ObjectiveRooms.Add(Int(p[i])); break;
                        case "room":
                            var r = new Room
                            {
                                Id = Int(p[1]), Floor = Int(p[2]), Archetype = p[3], Role = (RoomRole)Int(p[4]),
                                Rect = new GridRect(Int(p[5]), Int(p[6]), Int(p[7]), Int(p[8])),
                                CeilingDm = Int(p[9]), StairPartner = Int(p[10]), TreeDepth = Int(p[11]), PlatformSide = Int(p[12]),
                            };
                            r.Cells = UnRle(p[13], r.Rect.W * r.Rect.D);
                            if (r.Id != L.Rooms.Count) throw new FormatException("room ids must be consecutive");
                            L.Rooms.Add(r);
                            break;
                        case "conn":
                            L.Connections.Add(new Connection { A = Int(p[1]), B = Int(p[2]), Kind = (ConnectionKind)Int(p[3]), AlongZ = p[4] == "1",
                                Line = Int(p[5]), Start = Int(p[6]), Width = Int(p[7]) });
                            break;
                        case "item":
                            L.Items.Add(new PlacedItem { Kind = (ItemKind)Int(p[1]), DefId = p[2], Room = Int(p[3]), X = Int(p[4]), Z = Int(p[5]), W = Int(p[6]), D = Int(p[7]),
                                AccessX = Int(p[8]), AccessZ = Int(p[9]), Value = Int(p[10]), Parent = Int(p[11]) });
                            break;
                        case "env": L.Environment[p[1]] = line.Substring(5 + p[1].Length); break;
                        case "end": ended = true; break;
                        default: throw new FormatException("unknown record " + p[0]);
                    }
                }
                catch (IndexOutOfRangeException) { throw new FormatException("truncated line " + (li + 1)); }
            }
            if (!ended) throw new FormatException("missing end");
            return L;
        }

        private static string I(int v) => v.ToString(Inv);
        private static int Int(string s) => int.Parse(s, NumberStyles.AllowLeadingSign, Inv);
        private static ulong Hex(string s) => ulong.Parse(s.StartsWith("0x", StringComparison.Ordinal) ? s.Substring(2) : s, NumberStyles.HexNumber, Inv);

        /// <summary>Run-length cells: "code:count" runs joined by '.', e.g. "0:40.1:1.0:23".</summary>
        private static string Rle(byte[] cells)
        {
            var sb = new StringBuilder();
            int i = 0;
            while (i < cells.Length)
            {
                int j = i;
                while (j < cells.Length && cells[j] == cells[i]) j++;
                if (sb.Length > 0) sb.Append('.');
                sb.Append(I(cells[i])).Append(':').Append(I(j - i));
                i = j;
            }
            return sb.Length == 0 ? "-" : sb.ToString();
        }

        private static byte[] UnRle(string s, int length)
        {
            var cells = new byte[length];
            if (s == "-") return cells;
            int pos = 0;
            foreach (string run in s.Split('.'))
            {
                string[] kv = run.Split(':');
                byte code = byte.Parse(kv[0], Inv);
                int count = Int(kv[1]);
                if (count <= 0 || pos + count > length) throw new FormatException("cell runs exceed room size");
                for (int k = 0; k < count; k++) cells[pos++] = code;
            }
            if (pos != length) throw new FormatException("cell runs shorter than room size");
            return cells;
        }
    }
}
