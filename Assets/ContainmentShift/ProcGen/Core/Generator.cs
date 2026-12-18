using System;
using System.Collections.Generic;

namespace ContainmentShift.ProcGen
{
    public sealed class GeneratorOptions
    {
        public int MaxAttempts = 20;   // design rule: bounded attempts, then a known-safe fallback, never an endless loop
    }

    public sealed class GenerationResult
    {
        public FacilityLayout Layout;
        public bool Success;
        public bool FallbackUsed;
        public int AttemptsUsed;
        public List<string> RejectedReasons = new List<string>();
    }

    /// <summary>
    /// Facility generator, version pg-0.2.0 (0.2.0: stairwell doors only on short walls). Pipeline (each stage has its own seed stream, see <see cref="SeedTree"/>):
    ///   1 topology   logical room graph: per-floor main spine, branches, stairs, entry, extraction, landmark minimum
    ///   2 layout     grid embedding: attach each room to its parent along a shared wall, insert corridors when needed,
    ///                prune optional rooms that cannot fit, then open loops and observation windows between adjacent rooms
    ///   3 interiors  per room (seeded by room id): ceiling, columns, partition, platform, equipment with clearance
    ///   4 gameplay   objectives, loot, hazards (source-tag constrained), enemy spawns, environment, dynamic events
    ///   5 validation independent re-check of the finished layout; failure rejects the attempt
    /// </summary>
    public static class FacilityGenerator
    {
        public const string Version = "pg-0.2.0";
        public const int DoorWidth = 2;

        public static GenerationResult Generate(ContentCatalog catalog, string facilityArchetype, ulong facilitySeed, GeneratorOptions options = null)
        {
            options = options ?? new GeneratorOptions();
            FacilityArchetype fac = catalog.Facility(facilityArchetype) ?? throw new ArgumentException("unknown facility archetype " + facilityArchetype);
            var result = new GenerationResult();
            for (int attempt = 0; attempt <= options.MaxAttempts; attempt++)
            {
                bool fallback = attempt == options.MaxAttempts;
                result.AttemptsUsed = attempt + 1;
                FacilityLayout layout = Build(catalog, fac, facilitySeed, attempt, fallback, out string reason);
                if (layout == null) { result.RejectedReasons.Add("attempt " + attempt + ": " + reason); continue; }
                List<string> errors = LayoutValidator.Validate(layout, catalog);
                if (errors.Count > 0) { result.RejectedReasons.Add("attempt " + attempt + ": invalid: " + errors[0]); continue; }
                result.Layout = layout;
                result.Success = true;
                result.FallbackUsed = fallback;
                return result;
            }
            return result;
        }

        // ------------------------------------------------------------------ build

        private sealed class PlanNode
        {
            public int Parent = -1;
            public int Floor;
            public string Archetype;
            public RoomRole Role;
            public bool Essential;
            public int Depth;
            public bool CrossFloor;    // linked to its parent by stairs, not a door
        }

        private static FacilityLayout Build(ContentCatalog cat, FacilityArchetype fac, ulong seed, int attempt, bool fallback, out string reason)
        {
            reason = null;
            List<PlanNode> plan = Topology(cat, fac, new Rng(SeedTree.Topology(seed, attempt)), fallback);
            var layout = new FacilityLayout
            {
                GeneratorVersion = Version, CatalogVersion = cat.Version, CatalogHash = cat.Hash(), Archetype = fac.Id,
                FacilitySeed = seed, Attempt = attempt, Fallback = fallback, FloorDirection = fac.FloorDirection, FloorHeightM = fac.FloorHeightM,
            };
            if (!Embed(cat, fac, plan, layout, new Rng(SeedTree.Layout(seed, attempt)), fallback, out reason)) return null;
            foreach (Room r in layout.Rooms) BuildInterior(cat, layout, r, new Rng(SeedTree.Room(seed, r.Id)));
            if (!PlaceObjectives(cat, fac, layout, new Rng(SeedTree.Objectives(seed)), out reason)) return null;
            PlaceLoot(cat, layout, new Rng(SeedTree.Loot(seed)));
            PlaceHazards(cat, fac, layout, new Rng(SeedTree.Hazards(seed)));
            PlaceEnemies(cat, fac, layout, new Rng(SeedTree.Encounters(seed)));
            BuildEnvironment(cat, layout, new Rng(SeedTree.Environment(seed)), new Rng(SeedTree.Events(seed)));
            return layout;
        }

        // ------------------------------------------------------------------ 1 topology

        private static List<PlanNode> Topology(ContentCatalog cat, FacilityArchetype fac, Rng rng, bool fallback)
        {
            var nodes = new List<PlanNode>();
            var used = new Dictionary<string, int>(StringComparer.Ordinal);
            int floors = fallback ? fac.MinFloors : rng.RangeInclusive(fac.MinFloors, fac.MaxFloors);
            int extractionFloor = floors == 1 ? 0 : rng.RangeInclusive(1, floors - 1);
            double branchChance = fallback ? 0 : fac.BranchChance;

            int Add(int parent, string arch, RoomRole role, bool essential, bool crossFloor, int floor)
            {
                var n = new PlanNode { Parent = parent, Archetype = arch, Role = role, Essential = essential, CrossFloor = crossFloor, Floor = floor,
                    Depth = parent < 0 ? 0 : nodes[parent].Depth + 1 };
                nodes.Add(n);
                used[arch] = used.TryGetValue(arch, out int u) ? u + 1 : 1;
                return nodes.Count - 1;
            }

            int prevStair = -1;
            for (int f = 0; f < floors; f++)
            {
                int root = f == 0 ? Add(-1, fac.EntryArchetype, RoomRole.Entry, true, false, f)
                                  : Add(prevStair, fac.StairArchetype, RoomRole.Stair, true, true, f);
                var spine = new List<int> { root };
                int spineLen = fallback ? fac.MinSpine : rng.RangeInclusive(fac.MinSpine, fac.MaxSpine);
                for (int i = 0; i < spineLen; i++)
                {
                    string arch = PickFiller(cat, fac, rng, used, spineBias: true);
                    if (arch == null) break;
                    spine.Add(Add(spine[spine.Count - 1], arch, RoleOf(cat, arch), true, false, f));
                }
                int last = spine[spine.Count - 1];
                if (f == extractionFloor) Add(last, fac.ExtractionArchetype, RoomRole.Extraction, true, false, f);
                if (f < floors - 1)
                {
                    int stairParent = f == extractionFloor && spine.Count > 1 ? spine[rng.Range(1, spine.Count)] : last;
                    prevStair = Add(stairParent, fac.StairArchetype, RoomRole.Stair, true, false, f);
                }
                foreach (int s in spine.ToArray())
                    if (rng.Chance(branchChance)) Branch(s, 1);

                void Branch(int parent, int depth)
                {
                    string arch = PickFiller(cat, fac, rng, used, spineBias: false);
                    if (arch == null) return;
                    int n = Add(parent, arch, RoleOf(cat, arch), false, false, f);
                    if (depth < fac.MaxBranchDepth && rng.Chance(0.6)) Branch(n, depth + 1);
                    if (depth < fac.MaxBranchDepth && rng.Chance(branchChance * 0.3)) Branch(n, depth + 1);
                }
            }

            // Landmark minimum: convert spine fillers until met (or no landmark archetype is still allowed).
            int landmarks = 0;
            foreach (PlanNode n in nodes) if (n.Role == RoomRole.Landmark) landmarks++;
            for (int guard = 0; landmarks < fac.MinLandmarks && guard < 32; guard++)
            {
                var spineFillers = new List<int>();
                for (int i = 0; i < nodes.Count; i++) if (nodes[i].Essential && nodes[i].Role == RoomRole.Filler) spineFillers.Add(i);
                string lm = PickWhere(cat, fac, rng, used, a => (a.Roles & RoomRole.Landmark) != 0);
                if (spineFillers.Count == 0 || lm == null) break;
                PlanNode target = nodes[spineFillers[rng.Range(0, spineFillers.Count)]];
                used[target.Archetype]--;
                target.Archetype = lm; target.Role = RoomRole.Landmark;
                used[lm] = used.TryGetValue(lm, out int u) ? u + 1 : 1;
                landmarks++;
            }

            // Objective reserve: keep at least MaxObjectives objective-capable rooms, and make them unprunable.
            var capable = new List<int>();
            for (int i = 0; i < nodes.Count; i++)
                if (IsObjectiveCapable(cat, nodes[i])) capable.Add(i);
            for (int guard = 0; capable.Count < fac.MaxObjectives && guard < 32; guard++)
            {
                int best = -1;
                for (int i = 0; i < nodes.Count; i++)
                    if ((nodes[i].Role == RoomRole.Filler) && !capable.Contains(i) && (best < 0 || nodes[i].Depth > nodes[best].Depth)) best = i;
                string oa = PickWhere(cat, fac, rng, used, a => (a.Roles & RoomRole.Objective) != 0 && (a.Roles & RoomRole.Landmark) == 0);
                if (best < 0 || oa == null) break;
                used[nodes[best].Archetype]--;
                nodes[best].Archetype = oa;
                used[oa] = used.TryGetValue(oa, out int u) ? u + 1 : 1;
                capable.Add(best);
            }
            foreach (int i in capable) MarkEssential(nodes, i);
            return nodes;
        }

        private static bool IsObjectiveCapable(ContentCatalog cat, PlanNode n)
        {
            if (n.Role != RoomRole.Filler && n.Role != RoomRole.Landmark) return false;
            RoomArchetype a = cat.Room(n.Archetype);
            return a != null && (a.Roles & RoomRole.Objective) != 0;
        }

        private static void MarkEssential(List<PlanNode> nodes, int i)
        {
            for (int n = i; n >= 0 && !nodes[n].Essential; n = nodes[n].Parent) nodes[n].Essential = true;
            nodes[i].Essential = true;
        }

        private static RoomRole RoleOf(ContentCatalog cat, string arch) =>
            (cat.Room(arch).Roles & RoomRole.Landmark) != 0 ? RoomRole.Landmark : RoomRole.Filler;

        private static string PickFiller(ContentCatalog cat, FacilityArchetype fac, Rng rng, Dictionary<string, int> used, bool spineBias)
        {
            var w = new double[fac.WeightKeys.Length];
            for (int i = 0; i < w.Length; i++)
            {
                RoomArchetype a = cat.Room(fac.WeightKeys[i]);
                if (a == null || (a.Roles & RoomRole.Filler) == 0) continue;
                if (used.TryGetValue(a.Id, out int u) && u >= a.MaxPerFacility) continue;
                w[i] = fac.Weights[i] * (spineBias && (a.Roles & RoomRole.Landmark) != 0 ? 1.5 : 1.0);
            }
            int pick = rng.Weighted(w);
            return pick < 0 ? null : fac.WeightKeys[pick];
        }

        private static string PickWhere(ContentCatalog cat, FacilityArchetype fac, Rng rng, Dictionary<string, int> used, Func<RoomArchetype, bool> filter)
        {
            var w = new double[fac.WeightKeys.Length];
            for (int i = 0; i < w.Length; i++)
            {
                RoomArchetype a = cat.Room(fac.WeightKeys[i]);
                if (a == null || !filter(a)) continue;
                if (used.TryGetValue(a.Id, out int u) && u >= a.MaxPerFacility) continue;
                w[i] = fac.Weights[i];
            }
            int pick = rng.Weighted(w);
            return pick < 0 ? null : fac.WeightKeys[pick];
        }

        // ------------------------------------------------------------------ 2 layout

        private static bool Embed(ContentCatalog cat, FacilityArchetype fac, List<PlanNode> plan, FacilityLayout layout, Rng rng, bool fallback, out string reason)
        {
            reason = null;
            var roomOf = new int[plan.Count];
            for (int i = 0; i < plan.Count; i++) roomOf[i] = -1;
            int half = fac.MaxExtentM / 2;
            int floors = 0;

            for (int i = 0; i < plan.Count; i++)
            {
                PlanNode n = plan[i];
                floors = Math.Max(floors, n.Floor + 1);
                RoomArchetype arch = cat.Room(n.Archetype);
                if (n.Parent >= 0 && roomOf[n.Parent] < 0)
                {
                    if (n.Essential) { reason = "essential room under a pruned parent: " + n.Archetype; return false; }
                    layout.PrunedRooms++;
                    continue;
                }

                if (n.Parent < 0)
                {
                    int w = rng.RangeInclusive(arch.MinW, arch.MaxW), d = rng.RangeInclusive(arch.MinD, arch.MaxD);
                    roomOf[i] = AddRoom(layout, n, new GridRect(-w / 2, -d / 2, w, d), -1, arch, rng);
                    continue;
                }

                Room parent = layout.Rooms[roomOf[n.Parent]];
                if (n.CrossFloor)
                {
                    // Stair arrival: same shaft, next floor. The floor above is built after this one, so the shaft is the first thing on it.
                    if (!Fits(layout, parent.Rect, n.Floor, half)) { reason = "stair shaft blocked"; return false; }
                    roomOf[i] = AddRoom(layout, n, parent.Rect, parent.Id, arch, rng);
                    parent.StairPartner = roomOf[i];
                    layout.Rooms[roomOf[i]].StairPartner = parent.Id;
                    layout.Connections.Add(new Connection { A = parent.Id, B = roomOf[i], Kind = ConnectionKind.Stair });
                    continue;
                }

                if (TryAttach(cat, fac, layout, parent, n, arch, rng, half, out int roomId))
                {
                    roomOf[i] = roomId;
                    continue;
                }
                if (n.Essential) { reason = "could not embed essential " + n.Archetype + " on floor " + n.Floor; return false; }
                layout.PrunedRooms++;
            }
            layout.FloorCount = floors;
            layout.Entry = roomOf[0];

            foreach (Room r in layout.Rooms) if (r.Role == RoomRole.Extraction) layout.Extraction = r.Id;
            if (layout.Extraction < 0) { reason = "no extraction"; return false; }

            OpenLoopsAndWindows(cat, fac, layout, rng, fallback ? 0 : fac.LoopChance);
            return true;
        }

        private static int AddRoom(FacilityLayout layout, PlanNode n, GridRect rect, int parentRoom, RoomArchetype arch, Rng rng)
        {
            var r = new Room
            {
                Id = layout.Rooms.Count, Floor = n.Floor, Archetype = n.Archetype, Role = n.Role, Rect = rect,
                CeilingDm = rng.RangeInclusive(arch.MinCeilingDm, arch.MaxCeilingDm),
                TreeDepth = parentRoom < 0 ? 0 : layout.Rooms[parentRoom].TreeDepth + 1,
            };
            layout.Rooms.Add(r);
            return r.Id;
        }

        private static bool TryAttach(ContentCatalog cat, FacilityArchetype fac, FacilityLayout layout, Room parent, PlanNode n, RoomArchetype arch, Rng rng, int half, out int roomId)
        {
            roomId = -1;
            int w = rng.RangeInclusive(arch.MinW, arch.MaxW), d = rng.RangeInclusive(arch.MinD, arch.MaxD);
            bool parentIsCorridor = parent.Role == RoomRole.Corridor;

            // Compact placement: with probability fac.Compactness, look at several fitting spots and keep the one that
            // touches the most other rooms. Touching rooms are what later loops and windows can open between.
            bool compact = rng.Chance(fac.Compactness);
            for (int pass = 0; pass < 3; pass++)
            {
                if (pass == 1) { int t = w; w = d; d = t; }
                if (pass == 2) { w = arch.MinW; d = arch.MinD; }
                int[] sides = { 0, 1, 2, 3 };
                rng.Shuffle(sides);
                var fits = new List<GridRect>();
                foreach (int side in sides)
                    for (int t = 0; t < 3; t++)
                    {
                        if (!Adjacent(parent.Rect, side, w, d, Need(parentIsCorridor, false), rng, out GridRect rect)) break;
                        if (Fits(layout, rect, n.Floor, half)) fits.Add(rect);
                    }
                if (compact && fits.Count > 1)
                {
                    var scored = new List<GridRect>(fits);
                    scored.Sort((a, b) => Contact(layout, b, n.Floor, parent.Id).CompareTo(Contact(layout, a, n.Floor, parent.Id)));   // stable order not needed: ties keep List.Sort order deterministically
                    fits = scored;
                }
                foreach (GridRect rect in fits)
                {
                    roomId = AddRoom(layout, n, rect, parent.Id, arch, rng);
                    if (AddDoor(layout, parent.Id, roomId, rng)) return true;
                    layout.Rooms.RemoveAt(roomId);   // no room for a door on that wall; try elsewhere
                    roomId = -1;
                }
            }

            // Insert a corridor between parent and child.
            RoomArchetype corrArch = cat.Room(fac.CorridorArchetype);
            for (int k = 0; k < 8; k++)
            {
                int side = rng.Range(0, 4);
                int len = rng.RangeInclusive(corrArch.MinD, corrArch.MaxD), width = corrArch.MinW;
                int cw = side < 2 ? len : width, cd = side < 2 ? width : len;
                if (!Adjacent(parent.Rect, side, cw, cd, Need(parentIsCorridor, true), rng, out GridRect corr)) continue;
                if (!Fits(layout, corr, n.Floor, half)) continue;
                int[] sides = { 0, 1, 2, 3 };
                rng.Shuffle(sides);
                foreach (int side2 in sides)
                {
                    if (side2 == Opposite(side)) continue;
                    for (int t = 0; t < 3; t++)
                    {
                        if (!Adjacent(corr, side2, w, d, Need(true, false), rng, out GridRect rect)) break;
                        if (rect.Overlaps(corr) || !Fits(layout, rect, n.Floor, half)) continue;
                        var corrNode = new PlanNode { Floor = n.Floor, Archetype = corrArch.Id, Role = RoomRole.Corridor };
                        int connBefore = layout.Connections.Count;
                        int corrId = AddRoom(layout, corrNode, corr, parent.Id, corrArch, rng);
                        if (AddDoor(layout, parent.Id, corrId, rng))
                        {
                            roomId = AddRoom(layout, n, rect, corrId, arch, rng);
                            if (AddDoor(layout, corrId, roomId, rng)) { layout.CorridorsInserted++; return true; }
                            layout.Rooms.RemoveAt(roomId);
                            roomId = -1;
                        }
                        layout.Connections.RemoveRange(connBefore, layout.Connections.Count - connBefore);
                        layout.Rooms.RemoveAt(corrId);
                    }
                }
            }
            return false;
        }

        private static int Opposite(int side) => side ^ 1;

        private static int Contact(FacilityLayout layout, GridRect rect, int floor, int except)
        {
            int total = 0;
            foreach (Room r in layout.Rooms)
                if (r.Floor == floor && r.Id != except && SharedWall(rect, r.Rect, out _, out _, out int lo, out int hi)) total += hi - lo;
            return total;
        }

        // Wall overlap needed for a door: door width plus a 1 m margin each side, except on corridor ends.
        private static int Need(bool aIsCorridor, bool bIsCorridor) => DoorWidth + (aIsCorridor || bIsCorridor ? 0 : 2);

        /// <summary>Rectangle of size w x d touching parent on the given side (0 +X, 1 -X, 2 +Z, 3 -Z) with at least `need` metres of shared wall.</summary>
        private static bool Adjacent(GridRect p, int side, int w, int d, int need, Rng rng, out GridRect r)
        {
            r = default;
            if (side < 2)
            {
                int lo = p.Z - d + need, hi = p.MaxZ - need;
                if (lo > hi || d < need) return false;
                int z = rng.RangeInclusive(lo, hi);
                r = new GridRect(side == 0 ? p.MaxX : p.X - w, z, w, d);
            }
            else
            {
                int lo = p.X - w + need, hi = p.MaxX - need;
                if (lo > hi || w < need) return false;
                int x = rng.RangeInclusive(lo, hi);
                r = new GridRect(x, side == 2 ? p.MaxZ : p.Z - d, w, d);
            }
            return true;
        }

        private static bool Fits(FacilityLayout layout, GridRect rect, int floor, int half)
        {
            if (rect.X < -half || rect.Z < -half || rect.MaxX > half || rect.MaxZ > half) return false;
            foreach (Room r in layout.Rooms)
                if (r.Floor == floor && r.Rect.Overlaps(rect)) return false;
            return true;
        }

        /// <summary>Shared wall segment of two touching rectangles. False when they do not share a wall.</summary>
        public static bool SharedWall(GridRect a, GridRect b, out bool alongZ, out int line, out int lo, out int hi)
        {
            alongZ = false; line = lo = hi = 0;
            if (a.MaxX == b.X || b.MaxX == a.X)
            {
                alongZ = true; line = a.MaxX == b.X ? a.MaxX : a.X;
                lo = Math.Max(a.Z, b.Z); hi = Math.Min(a.MaxZ, b.MaxZ);
                return hi > lo;
            }
            if (a.MaxZ == b.Z || b.MaxZ == a.Z)
            {
                alongZ = false; line = a.MaxZ == b.Z ? a.MaxZ : a.Z;
                lo = Math.Max(a.X, b.X); hi = Math.Min(a.MaxX, b.MaxX);
                return hi > lo;
            }
            return false;
        }

        private static bool AddDoor(FacilityLayout layout, int a, int b, Rng rng, ConnectionKind kind = ConnectionKind.Door)
        {
            Room ra = layout.Rooms[a], rb = layout.Rooms[b];
            if (!SharedWall(ra.Rect, rb.Rect, out bool alongZ, out int line, out int lo, out int hi)) return false;
            // pg-0.2.0: a stairwell is entered only through a short wall. Its two flights and the opening in the slab above
            // fill the long sides, so a long-wall door would open onto a flight or a drop (Unity walk test, run 50222390805).
            if ((ra.Role == RoomRole.Stair && !ShortWall(ra.Rect, alongZ)) || (rb.Role == RoomRole.Stair && !ShortWall(rb.Rect, alongZ))) return false;
            bool corridor = ra.Role == RoomRole.Corridor || rb.Role == RoomRole.Corridor;
            int margin = corridor ? 0 : 1;
            int width = kind == ConnectionKind.Window ? Math.Min(4, hi - lo - 2 * margin) : DoorWidth;
            bool big = Math.Min(ra.Rect.W, ra.Rect.D) >= 8 && Math.Min(rb.Rect.W, rb.Rect.D) >= 8;
            if (kind == ConnectionKind.Door && big && hi - lo >= 7 && rng.Chance(0.5)) width = 3;
            if (width < 1 || hi - lo < width + 2 * margin) return false;
            int start = rng.RangeInclusive(lo + margin, hi - margin - width);
            foreach (Connection c in layout.Connections)   // keep openings on the same wall line apart
                if (c.Kind != ConnectionKind.Stair && c.AlongZ == alongZ && c.Line == line && layout.Rooms[c.A].Floor == ra.Floor &&
                    start < c.Start + c.Width + 1 && c.Start < start + width + 1)
                    return false;
            layout.Connections.Add(new Connection { A = a, B = b, Kind = kind, AlongZ = alongZ, Line = line, Start = start, Width = width });
            return true;
        }

        // A wall along Z (constant x) is as long as the rect's depth; along X, as long as its width.
        private static bool ShortWall(GridRect r, bool alongZ) => (alongZ ? r.D : r.W) <= Math.Min(r.W, r.D);

        private static bool Connected(FacilityLayout layout, int a, int b, ConnectionKind kind)
        {
            foreach (Connection c in layout.Connections)
                if (c.Kind == kind && ((c.A == a && c.B == b) || (c.A == b && c.B == a))) return true;
            return false;
        }

        private static bool HasTag(ContentCatalog cat, Room r, string tag) => Array.IndexOf(cat.Room(r.Archetype).Tags, tag) >= 0;

        private static void OpenLoopsAndWindows(ContentCatalog cat, FacilityArchetype fac, FacilityLayout layout, Rng rng, double loopChance)
        {
            int n = layout.Rooms.Count;
            for (int i = 0; i < n; i++)
                for (int j = i + 1; j < n; j++)
                {
                    Room a = layout.Rooms[i], b = layout.Rooms[j];
                    if (a.Floor != b.Floor || !SharedWall(a.Rect, b.Rect, out _, out _, out int lo, out int hi)) continue;
                    bool stairs = a.Role == RoomRole.Stair || b.Role == RoomRole.Stair;
                    if (!stairs && !Connected(layout, i, j, ConnectionKind.Door) && rng.Chance(loopChance)) AddDoor(layout, i, j, rng);
                    bool observes = (HasTag(cat, a, "observation") && b.Role == RoomRole.Landmark) || (HasTag(cat, b, "observation") && a.Role == RoomRole.Landmark);
                    if (observes && hi - lo >= 5 && rng.Chance(0.8)) AddDoor(layout, i, j, rng, ConnectionKind.Window);
                }
        }

        // ------------------------------------------------------------------ 3 interiors

        /// <summary>Cells just inside each door of this room (depth 0) and the clearance in front of them (depth 0..1).</summary>
        public static void DoorCells(FacilityLayout layout, Room room, List<int> doorCells, HashSet<int> protectedCells)
        {
            GridRect r = room.Rect;
            foreach (Connection c in layout.Connections)
            {
                if (c.Kind != ConnectionKind.Door || (c.A != room.Id && c.B != room.Id)) continue;
                for (int s = c.Start; s < c.Start + c.Width; s++)
                    for (int depth = 0; depth < 2; depth++)
                    {
                        int x, z;
                        if (c.AlongZ) { x = c.Line == r.X ? depth : r.W - 1 - depth; z = s - r.Z; }
                        else { z = c.Line == r.Z ? depth : r.D - 1 - depth; x = s - r.X; }
                        if (x < 0 || z < 0 || x >= r.W || z >= r.D) continue;
                        int idx = z * r.W + x;
                        if (depth == 0 && doorCells != null) doorCells.Add(idx);
                        protectedCells?.Add(idx);
                    }
            }
            if (room.Role == RoomRole.Stair && doorCells != null && doorCells.Count == 0) doorCells.Add((r.D / 2) * r.W + r.W / 2);
        }

        /// <summary>True when every anchor cell is free and all anchors are mutually reachable over free cells (4-neighbour).</summary>
        public static bool AnchorsConnected(byte[] cells, int w, int d, List<int> anchors)
        {
            if (anchors.Count == 0) return true;
            foreach (int a in anchors) if (Cell.Blocks(cells[a])) return false;
            var seen = new bool[cells.Length];
            var queue = new Queue<int>();
            queue.Enqueue(anchors[0]); seen[anchors[0]] = true;
            while (queue.Count > 0)
            {
                int c = queue.Dequeue(), x = c % w, z = c / w;
                if (x > 0) Visit(c - 1); if (x < w - 1) Visit(c + 1); if (z > 0) Visit(c - w); if (z < d - 1) Visit(c + w);
            }
            foreach (int a in anchors) if (!seen[a]) return false;
            return true;

            void Visit(int n) { if (!seen[n] && !Cell.Blocks(cells[n])) { seen[n] = true; queue.Enqueue(n); } }
        }

        private static void BuildInterior(ContentCatalog cat, FacilityLayout layout, Room room, Rng rng)
        {
            GridRect r = room.Rect;
            room.Cells = new byte[r.W * r.D];
            if (room.Role == RoomRole.Stair || room.Role == RoomRole.Corridor) return;
            RoomArchetype arch = cat.Room(room.Archetype);
            var doors = new List<int>();
            var prot = new HashSet<int>();
            DoorCells(layout, room, doors, prot);

            if (r.W >= 8 && r.D >= 8 && rng.Chance(arch.ColumnChance))
            {
                int spacing = rng.RangeInclusive(4, 5);
                for (int x = spacing; x < r.W - 1; x += spacing)
                    for (int z = spacing; z < r.D - 1; z += spacing)
                        if (!prot.Contains(z * r.W + x)) room.Cells[z * r.W + x] = Cell.Column;
                if (!AnchorsConnected(room.Cells, r.W, r.D, doors)) Clear(room, Cell.Column);
            }

            if (r.Area >= 36 && rng.Chance(arch.PartitionChance))
            {
                bool alongX = rng.Chance(0.5);
                int span = alongX ? r.W : r.D, across = alongX ? r.D : r.W;
                int at = rng.RangeInclusive(2, across - 3), gap = rng.RangeInclusive(0, span - 2);
                for (int s = 0; s < span; s++)
                {
                    if (s == gap || s == gap + 1) continue;
                    int idx = alongX ? at * r.W + s : s * r.W + at;
                    if (!prot.Contains(idx) && room.Cells[idx] == Cell.Free) room.Cells[idx] = Cell.Partition;
                }
                if (!AnchorsConnected(room.Cells, r.W, r.D, doors)) Clear(room, Cell.Partition);
            }

            if (room.CeilingDm >= 50 && rng.Chance(arch.PlatformChance)) room.PlatformSide = rng.Range(0, 4);

            var anchors = new List<int>(doors);
            foreach (EquipmentDef e in arch.Equipment)
            {
                if (!rng.Chance(e.Chance)) continue;
                int count = rng.RangeInclusive(e.MinCount, e.MaxCount);
                for (int k = 0; k < count; k++) TryPlace(layout, room, e.Id, e.W, e.D, e.AgainstWall, ItemKind.Equipment, rng, prot, anchors, 12);
            }
        }

        private static void Clear(Room room, byte code)
        {
            for (int i = 0; i < room.Cells.Length; i++) if (room.Cells[i] == code) room.Cells[i] = Cell.Free;
        }

        /// <summary>Places a blocking item without breaking reachability between doors and existing access cells. Returns the item index or -1.</summary>
        private static int TryPlace(FacilityLayout layout, Room room, string id, int iw, int id_, bool wall, ItemKind kind, Rng rng, HashSet<int> prot, List<int> anchors, int tries)
        {
            GridRect r = room.Rect;
            for (int t = 0; t < tries; t++)
            {
                int w = iw, d = id_, x, z, ax, az;
                if (wall)
                {
                    int side = rng.Range(0, 4);
                    if (side >= 2) { int tmp = w; w = d; d = tmp; }   // against an X wall the long side runs along Z
                    if (w > r.W - 2 || d > r.D - 2) continue;
                    switch (side)
                    {
                        case 0: x = rng.RangeInclusive(1, r.W - w - 1); z = 0; ax = x + w / 2; az = d; break;
                        case 1: x = rng.RangeInclusive(1, r.W - w - 1); z = r.D - d; ax = x + w / 2; az = z - 1; break;
                        case 2: x = 0; z = rng.RangeInclusive(1, r.D - d - 1); ax = w; az = z + d / 2; break;
                        default: x = r.W - w; z = rng.RangeInclusive(1, r.D - d - 1); ax = x - 1; az = z + d / 2; break;
                    }
                }
                else
                {
                    if (rng.Chance(0.5)) { int tmp = w; w = d; d = tmp; }
                    if (w > r.W - 4 || d > r.D - 4) continue;
                    x = rng.RangeInclusive(2, r.W - w - 2); z = rng.RangeInclusive(2, r.D - d - 2);
                    int face = rng.Range(0, 4);
                    ax = face == 0 ? x + w : face == 1 ? x - 1 : x + w / 2;
                    az = face == 2 ? z + d : face == 3 ? z - 1 : z + d / 2;
                }
                if (ax < 0 || az < 0 || ax >= r.W || az >= r.D) continue;
                int access = az * r.W + ax;
                if (Cell.Blocks(room.Cells[access])) continue;
                bool ok = true;
                for (int zz = z; zz < z + d && ok; zz++)
                    for (int xx = x; xx < x + w && ok; xx++)
                    {
                        int idx = zz * r.W + xx;
                        if (idx == access || prot.Contains(idx) || room.Cells[idx] != Cell.Free) ok = false;
                    }
                if (!ok) continue;
                for (int zz = z; zz < z + d; zz++) for (int xx = x; xx < x + w; xx++) room.Cells[zz * r.W + xx] = Cell.Equipment;
                anchors.Add(access);
                if (!AnchorsConnected(room.Cells, r.W, r.D, anchors))
                {
                    anchors.RemoveAt(anchors.Count - 1);
                    for (int zz = z; zz < z + d; zz++) for (int xx = x; xx < x + w; xx++) room.Cells[zz * r.W + xx] = Cell.Free;
                    continue;
                }
                layout.Items.Add(new PlacedItem { Kind = kind, DefId = id, Room = room.Id, X = x, Z = z, W = w, D = d, AccessX = ax, AccessZ = az });
                return layout.Items.Count - 1;
            }
            return -1;
        }

        // ------------------------------------------------------------------ 4 gameplay

        /// <summary>Room graph distance (traversable connections) from the entry. Unreachable rooms get -1.</summary>
        public static int[] Distances(FacilityLayout layout, int from)
        {
            var dist = new int[layout.Rooms.Count];
            for (int i = 0; i < dist.Length; i++) dist[i] = -1;
            if (from < 0) return dist;
            var adj = Adjacency(layout);
            var q = new Queue<int>();
            dist[from] = 0; q.Enqueue(from);
            while (q.Count > 0)
            {
                int c = q.Dequeue();
                foreach (int n in adj[c]) if (dist[n] < 0) { dist[n] = dist[c] + 1; q.Enqueue(n); }
            }
            return dist;
        }

        public static List<int>[] Adjacency(FacilityLayout layout)
        {
            var adj = new List<int>[layout.Rooms.Count];
            for (int i = 0; i < adj.Length; i++) adj[i] = new List<int>();
            foreach (Connection c in layout.Connections)
                if (c.IsTraversable && !adj[c.A].Contains(c.B)) { adj[c.A].Add(c.B); adj[c.B].Add(c.A); }
            return adj;
        }

        private static bool PlaceObjectives(ContentCatalog cat, FacilityArchetype fac, FacilityLayout layout, Rng rng, out string reason)
        {
            reason = null;
            var candidates = new List<int>();
            foreach (Room r in layout.Rooms)
                if ((r.Role == RoomRole.Filler || r.Role == RoomRole.Landmark) && (cat.Room(r.Archetype).Roles & RoomRole.Objective) != 0)
                    candidates.Add(r.Id);
            if (candidates.Count < fac.MinObjectives) { reason = "only " + candidates.Count + " objective-capable rooms"; return false; }
            int k = Math.Min(candidates.Count, rng.RangeInclusive(fac.MinObjectives, fac.MaxObjectives));
            for (int n = 0; n < k; n++)
            {
                var w = new double[candidates.Count];
                for (int i = 0; i < w.Length; i++) { int depth = layout.Rooms[candidates[i]].TreeDepth + 1; w[i] = depth * depth; }
                int pick = rng.Weighted(w);
                int roomId = candidates[pick];
                candidates.RemoveAt(pick);
                layout.ObjectiveRooms.Add(roomId);

                var hosts = new List<int>();
                for (int i = 0; i < layout.Items.Count; i++)
                {
                    PlacedItem it = layout.Items[i];
                    if (it.Room != roomId || it.Kind != ItemKind.Equipment) continue;
                    foreach (EquipmentDef e in cat.Room(layout.Rooms[roomId].Archetype).Equipment)
                        if (e.Id == it.DefId && e.ObjectiveCandidate) { hosts.Add(i); break; }
                }
                if (hosts.Count > 0)
                {
                    PlacedItem host = layout.Items[hosts[rng.Range(0, hosts.Count)]];
                    layout.Items.Add(new PlacedItem { Kind = ItemKind.Objective, DefId = "objective:" + host.DefId, Room = roomId, X = host.X, Z = host.Z, W = host.W, D = host.D,
                        AccessX = host.AccessX, AccessZ = host.AccessZ, Parent = layout.Items.IndexOf(host) });
                }
                else
                {
                    Room room = layout.Rooms[roomId];
                    var doors = new List<int>(); var prot = new HashSet<int>();
                    DoorCells(layout, room, doors, prot);
                    var anchors = new List<int>(doors);
                    foreach (PlacedItem it in layout.Items) if (it.Room == roomId && it.Kind == ItemKind.Equipment) anchors.Add(it.AccessZ * room.Rect.W + it.AccessX);
                    int idx = TryPlace(layout, room, "objective_terminal", 1, 1, true, ItemKind.Objective, rng, prot, anchors, 40);
                    if (idx < 0) { reason = "no space for an objective in room " + roomId; return false; }
                }
            }
            return true;
        }

        private static List<int> ReachableFreeCells(FacilityLayout layout, Room room)
        {
            var doors = new List<int>(); var prot = new HashSet<int>();
            DoorCells(layout, room, doors, prot);
            var result = new List<int>();
            if (doors.Count == 0) return result;
            int w = room.Rect.W, d = room.Rect.D;
            var seen = new bool[room.Cells.Length];
            var q = new Queue<int>();
            foreach (int s in doors) if (!seen[s] && !Cell.Blocks(room.Cells[s])) { seen[s] = true; q.Enqueue(s); }
            while (q.Count > 0)
            {
                int c = q.Dequeue();
                if (!prot.Contains(c)) result.Add(c);
                int x = c % w, z = c / w;
                if (x > 0) V(c - 1); if (x < w - 1) V(c + 1); if (z > 0) V(c - w); if (z < d - 1) V(c + w);
            }
            result.Sort();
            return result;

            void V(int n) { if (!seen[n] && !Cell.Blocks(room.Cells[n])) { seen[n] = true; q.Enqueue(n); } }
        }

        private static void PlaceLoot(ContentCatalog cat, FacilityLayout layout, Rng rng)
        {
            var weights = new double[cat.Loot.Count];
            for (int i = 0; i < weights.Length; i++) weights[i] = cat.Loot[i].Weight;
            foreach (Room room in layout.Rooms)
            {
                if (room.Role == RoomRole.Stair) continue;
                double per = cat.Room(room.Archetype).LootPerRoom;
                int n = (int)Math.Floor(per) + (rng.Chance(per - Math.Floor(per)) ? 1 : 0);
                if (n == 0 || weights.Length == 0) continue;
                List<int> free = ReachableFreeCells(layout, room);
                var taken = new HashSet<int>();
                foreach (PlacedItem it in layout.Items) if (it.Room == room.Id && it.Kind == ItemKind.Loot) taken.Add(it.Z * room.Rect.W + it.X);
                for (int k = 0; k < n && free.Count > taken.Count; k++)
                {
                    int cell;
                    do cell = free[rng.Range(0, free.Count)]; while (taken.Contains(cell));
                    taken.Add(cell);
                    LootDef def = cat.Loot[rng.Weighted(weights)];
                    int x = cell % room.Rect.W, z = cell / room.Rect.W;
                    layout.Items.Add(new PlacedItem { Kind = ItemKind.Loot, DefId = def.Id, Room = room.Id, X = x, Z = z, AccessX = x, AccessZ = z,
                        Value = rng.RangeInclusive(def.MinValue, def.MaxValue) });
                }
            }
        }

        private static void PlaceHazards(ContentCatalog cat, FacilityArchetype fac, FacilityLayout layout, Rng rng)
        {
            foreach (Room room in layout.Rooms)
            {
                if (room.Role == RoomRole.Entry || room.Role == RoomRole.Extraction || room.Role == RoomRole.Stair) continue;
                if (!rng.Chance(fac.HazardDensity)) continue;
                string[] tags = cat.Room(room.Archetype).Tags;
                var w = new double[cat.Hazards.Count];
                for (int i = 0; i < w.Length; i++)
                    foreach (string t in cat.Hazards[i].RequiresAnyTag)
                        if (Array.IndexOf(tags, t) >= 0) { w[i] = cat.Hazards[i].Weight; break; }
                int pick = rng.Weighted(w);
                if (pick < 0) continue;
                layout.Items.Add(new PlacedItem { Kind = ItemKind.Hazard, DefId = cat.Hazards[pick].Id, Room = room.Id, X = 0, Z = 0, W = room.Rect.W, D = room.Rect.D,
                    Value = rng.RangeInclusive(1, 3) });
            }
        }

        private static void PlaceEnemies(ContentCatalog cat, FacilityArchetype fac, FacilityLayout layout, Rng rng)
        {
            if (cat.Enemies.Count == 0) return;
            int count = rng.RangeInclusive(fac.MinEnemies, fac.MaxEnemies);
            int[] dist = Distances(layout, layout.Entry);
            var ew = new double[cat.Enemies.Count];
            for (int i = 0; i < ew.Length; i++) ew[i] = cat.Enemies[i].Weight;
            for (int k = 0; k < count; k++)
            {
                EnemyDef def = cat.Enemies[rng.Weighted(ew)];
                var rooms = new List<int>();
                foreach (Room r in layout.Rooms)
                    if (dist[r.Id] >= def.MinEntrySteps && (r.Role == RoomRole.Filler || r.Role == RoomRole.Landmark)) rooms.Add(r.Id);
                if (rooms.Count == 0) continue;
                Room room = layout.Rooms[rooms[rng.Range(0, rooms.Count)]];
                List<int> free = ReachableFreeCells(layout, room);
                if (free.Count == 0) continue;
                int cell = free[rng.Range(0, free.Count)];
                int x = cell % room.Rect.W, z = cell / room.Rect.W;
                layout.Items.Add(new PlacedItem { Kind = ItemKind.EnemySpawn, DefId = def.Id, Room = room.Id, X = x, Z = z, AccessX = x, AccessZ = z, Value = 1 });
            }
        }

        private static readonly string[] Lighting = { "normal", "flicker", "emergency", "dark" };
        private static readonly double[] LightingWeights = { 3, 2, 2, 1 };
        private static readonly string[] EventTypes = { "pipe_burst", "power_surge", "lockdown", "gas_release" };
        private static readonly string[] EventTags = { "water", "power", "", "gas" };

        private static void BuildEnvironment(ContentCatalog cat, FacilityLayout layout, Rng env, Rng events)
        {
            int power = env.Range(0, 3);
            layout.Environment["power_level"] = power == 0 ? "none" : power == 1 ? "partial" : "full";
            for (int f = 0; f < layout.FloorCount; f++)
                layout.Environment["floor" + f + ".powered"] = (power == 2 || (power == 1 && env.Chance(0.5))) ? "1" : "0";
            layout.Environment["temperature_c"] = env.RangeInclusive(-5, 45).ToString(System.Globalization.CultureInfo.InvariantCulture);
            layout.Environment["lighting"] = Lighting[env.Weighted(LightingWeights)];

            int n = events.RangeInclusive(1, 3);
            for (int k = 0; k < n; k++)
            {
                int type = events.Range(0, EventTypes.Length);
                var rooms = new List<int>();
                foreach (Room r in layout.Rooms)
                    if (r.Role != RoomRole.Stair && (EventTags[type].Length == 0 || HasTag(cat, r, EventTags[type]))) rooms.Add(r.Id);
                if (rooms.Count == 0) continue;
                int room = rooms[events.Range(0, rooms.Count)];
                layout.Environment["event." + k] = EventTypes[type] + " room=" + room + " t=" + events.RangeInclusive(60, 900) + "s";
            }
        }
    }
}
