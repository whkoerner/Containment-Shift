using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Text;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace ContainmentShift.ProcGen.Unity
{
    /// <summary>
    /// <summary>Checks generated geometry against the Annex player capsule and walks extraction routes using Unity physics.</summary>
    public sealed class ProcGenWalkTest : MonoBehaviour
    {
        private const float Cell = 0.5f, Height = 1.8f, Step = 0.3f;
        private const float PlayerRadius = 0.3f, PlayerStep = 0.3f, PlayerSlope = 45f, PlayerSkin = 0.08f;
        // Gap between the probe capsule and the surface. On a slope the capsule's perpendicular clearance is (radius + Lift) * cos(slope),
        // which must exceed Radius: 0.06 m was too little for a 32-degree flight (first CI run: no standing spots on any stair).
        private const float Lift = 0.15f;
        private static readonly string[] Archetypes = { "pump_annex", "research_wing", "deep_plant" };

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Boot()
        {
            string[] a = Environment.GetCommandLineArgs();
            if (Array.IndexOf(a, "-pgWalkTest") < 0) return;
            new GameObject("ProcGenWalkTest").AddComponent<ProcGenWalkTest>();
        }

        private static string Arg(string key, string fallback)
        {
            string[] a = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(a, key);
            return i >= 0 && i + 1 < a.Length ? a[i + 1] : fallback;
        }

        private System.Collections.IEnumerator Start()
        {
            int seeds = int.TryParse(Arg("-pgWalkTest", "10"), out int n) ? n : 10;
            int first = int.TryParse(Arg("-pgWalkStart", "0"), out int start) ? start : 0;
            float radius = Arg("-pgWalkProbe", "player") == "margin" ? 0.35f : PlayerRadius;
            string[] styles = Arg("-pgWalkStyles", "Ramp,Switchback").Split(',');
            ProcGenDemo demo = FindAnyObjectByType<ProcGenDemo>();
            if (demo == null) demo = new GameObject("Facility").AddComponent<ProcGenDemo>();
            bool switchbackAllPass = true;
            yield return null;
            foreach (string styleName in styles)
            {
                var style = (ProcGenDemo.StairStyle)Enum.Parse(typeof(ProcGenDemo.StairStyle), styleName);
                foreach (string arch in Archetypes)
                {
                    int ok = 0, spawnOk = 0, reachExit = 0, walkOk = 0, objTotal = 0, objReached = 0, roomsTotal = 0, roomsReached = 0, roomsWalked = 0;
                    long ms = 0;
                    for (int i = first; i < first + seeds; i++)
                    {
                        demo.ConfigureWalkable(style);
                        demo.SetFacility("1", arch, i);
                        demo.Build();
                        yield return null; // let destroyed objects from the previous facility go
                        FacilityLayout layout = demo.CurrentLayout;
                        if (layout == null) { Debug.Log($"[ProcGenWalk] RESULT style={style} archetype={arch} index={i} generated=False"); continue; }
                        Physics.SyncTransforms();
                        var sw = Stopwatch.StartNew();
                        Report r = Check(demo, layout, radius);
                        ms += sw.ElapsedMilliseconds;
                        if (r.SpawnClear) spawnOk++;
                        if (r.ExtractionReachable) reachExit++;
                        if (r.Walked) walkOk++;
                        objTotal += r.Objectives; objReached += r.ObjectivesReached;
                        roomsTotal += r.Rooms; roomsReached += r.RoomsReached;
                        roomsWalked += r.RoomsWalked;
                        bool pass = r.SpawnClear && r.ExtractionReachable && r.Walked &&
                            r.ObjectivesReached == r.Objectives && r.RoomsWalked == r.Rooms;
                        if (pass) ok++;
                        Debug.Log($"[ProcGenWalk] RESULT style={style} archetype={arch} index={i} seed={Seeds.Hex(layout.FacilitySeed)} floors={layout.FloorCount} " +
                                  $"spawnClear={r.SpawnClear} extractionReachable={r.ExtractionReachable} walked={r.Walked} objectives={r.ObjectivesReached}/{r.Objectives} " +
                                  $"rooms={r.RoomsReached}/{r.Rooms} roomsWalked={r.RoomsWalked}/{r.Rooms} spots={r.Spots} walkDetail={r.WalkDetail} unreached={r.Unreached}");
                    }
                    if (style == ProcGenDemo.StairStyle.Switchback && ok != seeds) switchbackAllPass = false;
                    Debug.Log($"[ProcGenWalk] SUMMARY style={style} probeRadius={radius:F2} archetype={arch} facilities={seeds} pass={ok} spawnClear={spawnOk} extractionReachable={reachExit} " +
                              $"walked={walkOk} objectivesReached={objReached}/{objTotal} roomsReached={roomsReached}/{roomsTotal} roomsWalked={roomsWalked}/{roomsTotal} checkMs={ms}");
                }
            }
            Debug.Log($"[ProcGenWalk] DONE switchbackAllPass={switchbackAllPass}");
            Application.Quit(switchbackAllPass ? 0 : 1);
        }

        private struct Report
        {
            public bool SpawnClear, ExtractionReachable, Walked;
            public int Objectives, ObjectivesReached, Rooms, RoomsReached, RoomsWalked, Spots;
            public string WalkDetail, Unreached;
        }

        private struct Spot { public Vector3 P; public int Room; }

        private static Report Check(ProcGenDemo demo, FacilityLayout layout, float radius)
        {
            var rep = new Report { WalkDetail = "-", Unreached = "" };
            var spots = new List<Spot>();
            var byColumn = new Dictionary<long, List<int>>();
            var hits = new RaycastHit[32];

            // 1. standing spots per room footprint (rooms on different floors may overlap in plan)
            for (int ri = 0; ri < layout.Rooms.Count; ri++)
            {
                Room room = layout.Rooms[ri];
                Vector3 origin = demo.FloorOrigin(room.Floor);
                float floorTop = origin.y;
                for (float x = room.Rect.X + Cell / 2f; x < room.Rect.MaxX; x += Cell)
                    for (float z = room.Rect.Z + Cell / 2f; z < room.Rect.MaxZ; z += Cell)
                    {
                        Vector3 top = new Vector3(origin.x + x, floorTop + layout.FloorHeightM - 0.25f, origin.z + z);
                        int count = Physics.RaycastNonAlloc(top, Vector3.down, hits, layout.FloorHeightM + 0.5f, ~0, QueryTriggerInteraction.Ignore);
                        for (int h = 0; h < count; h++)
                        {
                            if (hits[h].normal.y < 0.7f) continue;
                            Vector3 p = hits[h].point;
                            Vector3 a = p + Vector3.up * (radius + Lift), b = p + Vector3.up * (Height - radius);
                            if (Physics.CheckCapsule(a, b, radius, ~0, QueryTriggerInteraction.Ignore)) continue;
                            long key = Key(Mathf.RoundToInt((p.x - Cell / 2f) / Cell), Mathf.RoundToInt((p.z - Cell / 2f) / Cell));
                            if (!byColumn.TryGetValue(key, out List<int> list)) byColumn[key] = list = new List<int>();
                            bool dup = false;
                            foreach (int s in list) if (Mathf.Abs(spots[s].P.y - p.y) < 0.05f) { dup = true; break; }
                            if (dup) continue;
                            list.Add(spots.Count);
                            spots.Add(new Spot { P = p, Room = ri });
                        }
                    }
            }
            int gridCount = spots.Count;
            if (radius == PlayerRadius) AddFlatCellCentres(demo, layout, spots);
            rep.Spots = spots.Count;

            // 2. graph
            var adj = new List<int>[spots.Count];
            for (int i = 0; i < spots.Count; i++) adj[i] = new List<int>();
            for (int i = 0; i < gridCount; i++)
            {
                int cx = Mathf.RoundToInt((spots[i].P.x - Cell / 2f) / Cell), cz = Mathf.RoundToInt((spots[i].P.z - Cell / 2f) / Cell);
                for (int dx = -1; dx <= 1; dx++)
                    for (int dz = -1; dz <= 1; dz++)
                    {
                        if (dx == 0 && dz == 0) continue;
                        int j = Near(byColumn, spots, cx + dx, cz + dz, spots[i].P.y, SlopeReach(dx, dz));
                        if (j < 0) continue;
                        if (!Climbable(spots[i].P, spots[j].P)) continue;
                        if (dx != 0 && dz != 0 && (Near(byColumn, spots, cx + dx, cz, spots[i].P.y, SlopeReach(dx, 0)) < 0 || Near(byColumn, spots, cx, cz + dz, spots[i].P.y, SlopeReach(0, dz)) < 0)) continue;
                        Vector3 mid = (spots[i].P + spots[j].P) / 2f + Vector3.up * 0.05f;
                        if (Physics.CheckCapsule(mid + Vector3.up * (radius + Lift), mid + Vector3.up * (Height - radius), radius, ~0, QueryTriggerInteraction.Ignore)) continue;
                        adj[i].Add(j);
                    }
            }

            LinkFlatCentres(spots, byColumn, adj, gridCount, radius);

            // Links are found from each spot's side; a column with spots at two heights can make that one-sided. Walking is
            // symmetric for every link the rules accept (step and slope limits are symmetric), so mirror every link.
            for (int i = 0; i < adj.Length; i++)
                foreach (int j in adj[i].ToArray())
                    if (!adj[j].Contains(i)) adj[j].Add(i);

            // 3. spawn in the entry room, reachability
            Room entry = layout.Rooms[layout.Entry];
            int spawn = Closest(spots, entry, demo.FloorOrigin(entry.Floor), layout.Entry);
            rep.SpawnClear = spawn >= 0;
            rep.Rooms = layout.Rooms.Count;
            foreach (PlacedItem item in layout.Items)
                if (item.Kind == ItemKind.Objective) rep.Objectives++;
            if (spawn < 0) return rep;
            var prev = new int[spots.Count];
            for (int i = 0; i < prev.Length; i++) prev[i] = -2;
            var queue = new Queue<int>();
            queue.Enqueue(spawn);
            prev[spawn] = -1;
            var roomReached = new bool[layout.Rooms.Count];
            while (queue.Count > 0)
            {
                int u = queue.Dequeue();
                roomReached[spots[u].Room] = true;
                foreach (int v in adj[u]) if (prev[v] == -2) { prev[v] = u; queue.Enqueue(v); }
            }
            var unreached = new StringBuilder();
            for (int ri = 0; ri < roomReached.Length; ri++)
            {
                if (roomReached[ri]) rep.RoomsReached++;
                else unreached.Append(ri).Append(':').Append(layout.Rooms[ri].Role).Append(',');
            }
            rep.Unreached = unreached.Length > 0 ? unreached.ToString().TrimEnd(',') : "none";
            // For each door between a reached and an unreached room, name what a player-sized capsule hits in the doorway.
            var blocked = new StringBuilder();
            foreach (Connection c in layout.Connections)
            {
                if (c.Kind != ConnectionKind.Door || roomReached[c.A] == roomReached[c.B]) continue;
                Room ra = layout.Rooms[c.A];
                Vector3 o = demo.FloorOrigin(ra.Floor);
                Vector3 centre = o + (c.AlongZ ? new Vector3(c.Line, 0f, c.Start + c.Width / 2f) : new Vector3(c.Start + c.Width / 2f, 0f, c.Line));
                Collider[] hitsAt = Physics.OverlapCapsule(centre + Vector3.up * (PlayerRadius + 0.15f), centre + Vector3.up * (Height - PlayerRadius), PlayerRadius, ~0, QueryTriggerInteraction.Ignore);
                int nA = 0, nB = 0, crossing = 0;
                for (int si = 0; si < spots.Count; si++)
                {
                    if ((spots[si].P - centre).sqrMagnitude > 1.2f * 1.2f) continue;
                    if (spots[si].Room == c.A) { nA++; foreach (int sj in adj[si]) if (spots[sj].Room == c.B) crossing++; }
                    else if (spots[si].Room == c.B) nB++;
                }
                blocked.Append($"[door {c.A}->{c.B} at {centre.x:F1},{centre.y:F1},{centre.z:F1} spotsA={nA} spotsB={nB} links={crossing}:");
                foreach (Collider h in hitsAt) blocked.Append(' ').Append(h.transform.parent != null ? h.transform.parent.name + "/" : "").Append(h.name).Append($"@{h.bounds.center.y:F1}");
                blocked.Append(']');
            }
            if (blocked.Length > 0) rep.Unreached += " blockers=" + blocked.ToString().Replace(' ', '_');
            rep.ExtractionReachable = roomReached[layout.Extraction];
            var physicallyReached = new bool[layout.Rooms.Count];
            var passedTargets = new Dictionary<int, bool>();
            for (int i = 0; i < layout.Rooms.Count; i++)
            {
                Room room = layout.Rooms[i];
                int target = Closest(spots, room, demo.FloorOrigin(room.Floor), i, prev);
                if (target < 0) continue;
                physicallyReached[i] = WalkTo(spots, prev, target, passedTargets, out string detail);
                if (physicallyReached[i]) rep.RoomsWalked++;
                if (i == layout.Extraction)
                {
                    rep.Walked = physicallyReached[i];
                    rep.WalkDetail = detail;
                }
                else if (!physicallyReached[i])
                    rep.Unreached += " physical_room=" + i + ":" + detail;
            }

            foreach (PlacedItem item in layout.Items)
            {
                if (item.Kind != ItemKind.Objective) continue;
                Room room = layout.Rooms[item.Room];
                Vector3 access = demo.FloorOrigin(room.Floor) +
                    new Vector3(room.Rect.X + item.AccessX + 0.5f, 0f, room.Rect.Z + item.AccessZ + 0.5f);
                int target = ClosestTo(spots, access, item.Room, prev, 0.5f);
                if (target >= 0 && WalkTo(spots, prev, target, passedTargets, out _))
                    rep.ObjectivesReached++;
                else
                    rep.Unreached += " objective_access=" + item.Room + ":" + item.DefId;
            }
            return rep;
        }

        private static bool WalkTo(List<Spot> spots, int[] previous, int target,
            Dictionary<int, bool> successfulRoutes, out string detail)
        {
            if (successfulRoutes.TryGetValue(target, out bool passed) && passed)
            {
                detail = "verified";
                return true;
            }
            var path = new List<Vector3>();
            for (int i = target; i >= 0; i = previous[i]) path.Add(spots[i].P);
            path.Reverse();
            bool result = Walk(path, out detail);
            successfulRoutes[target] = result;
            return result;
        }

        private static void AddFlatCellCentres(ProcGenDemo demo, FacilityLayout layout, List<Spot> spots)
        {
            // Supplement the regular stair samples with centred, player-sized capsules on flat room floors.
            foreach (Room room in layout.Rooms)
            {
                if (room.Role == RoomRole.Stair) continue;
                Vector3 origin = demo.FloorOrigin(room.Floor);
                for (int x = 0; x < room.Rect.W; x++)
                    for (int z = 0; z < room.Rect.D; z++)
                    {
                        if (CellBlocks(room, x, z)) continue;
                        Vector3 centre = origin + new Vector3(room.Rect.X + x + 0.5f, 0, room.Rect.Z + z + 0.5f);
                        if (!Physics.Raycast(centre + Vector3.up * 0.15f, Vector3.down, out RaycastHit floor, 0.3f,
                                ~0, QueryTriggerInteraction.Ignore) || floor.normal.y < 0.99f ||
                            Mathf.Abs(floor.point.y - centre.y) > 0.06f) continue;
                        Vector3 foot = floor.point;
                        if (!Physics.CheckCapsule(foot + Vector3.up * (PlayerRadius + 0.03f),
                                foot + Vector3.up * (Height - PlayerRadius), PlayerRadius, ~0, QueryTriggerInteraction.Ignore))
                            spots.Add(new Spot { P = foot, Room = room.Id });
                    }
            }
        }

        private static bool CellBlocks(Room room, int x, int z) =>
            ContainmentShift.ProcGen.Cell.Blocks(room.CellAt(x, z));

        private static void LinkFlatCentres(List<Spot> spots, Dictionary<long, List<int>> grid,
            List<int>[] adj, int gridCount, float radius)
        {
            var centres = new Dictionary<long, List<int>>();
            for (int i = gridCount; i < spots.Count; i++)
            {
                Vector3 p = spots[i].P;
                long key = Key(Mathf.FloorToInt(p.x), Mathf.FloorToInt(p.z));
                if (!centres.TryGetValue(key, out var column)) centres[key] = column = new List<int>();
                column.Add(i);
            }
            for (int i = gridCount; i < spots.Count; i++)
            {
                Vector3 p = spots[i].P;
                int x = Mathf.FloorToInt(p.x), z = Mathf.FloorToInt(p.z);
                for (int dx = -1; dx <= 1; dx++)
                    for (int dz = -1; dz <= 1; dz++)
                    {
                        if (centres.TryGetValue(Key(x + dx, z + dz), out var anchors))
                            foreach (int j in anchors)
                                if (j > i) LinkFlat(spots, adj, i, j, radius);
                        if (grid.TryGetValue(Key(2 * x + dx, 2 * z + dz), out var regular))
                            foreach (int j in regular) LinkFlat(spots, adj, i, j, radius);
                    }
            }
        }

        private static void LinkFlat(List<Spot> spots, List<int>[] adj, int i, int j, float radius)
        {
            Vector3 from = spots[i].P;
            Vector3 to = spots[j].P;
            Vector3 delta = to - from;
            if (Mathf.Abs(delta.y) > 0.06f || delta.sqrMagnitude < 0.01f || delta.sqrMagnitude > 1.02f) return;
            if (!Physics.Raycast((from + to) * 0.5f + Vector3.up * 0.15f, Vector3.down,
                    out RaycastHit floor, 0.3f, ~0, QueryTriggerInteraction.Ignore) ||
                floor.normal.y < 0.99f || Mathf.Abs(floor.point.y - from.y) > 0.06f) return;
            Vector3 low = from + Vector3.up * (radius + 0.03f);
            Vector3 high = from + Vector3.up * (Height - radius);
            if (Physics.CapsuleCast(low, high, radius, delta.normalized, delta.magnitude, ~0,
                    QueryTriggerInteraction.Ignore)) return;
            adj[i].Add(j);
            adj[j].Add(i);
        }

        private static bool Walk(List<Vector3> path, out string detail)
        {
            var go = new GameObject("Walker");
            var cc = go.AddComponent<CharacterController>();
            cc.radius = PlayerRadius;
            cc.height = Height;
            cc.center = new Vector3(0f, Height / 2f, 0f);
            cc.stepOffset = PlayerStep;
            cc.slopeLimit = PlayerSlope;
            cc.skinWidth = PlayerSkin;
            cc.minMoveDistance = 0.001f;
            go.transform.position = path[0] + Vector3.up * 0.05f;
            Physics.SyncTransforms();
            const float dt = 0.02f, speed = 3.5f;
            float vy = 0f;
            int steps = 0;
            detail = "ok";
            bool ok = true;
            for (int w = 1; w < path.Count && ok; w++)
            {
                Vector3 target = path[w];
                float budget = 3f, bestDist = float.MaxValue, sinceProgress = 0f;
                while (true)
                {
                    Vector3 pos = go.transform.position;
                    Vector3 flat = new Vector3(target.x - pos.x, 0f, target.z - pos.z);
                    float d = flat.magnitude;
                    if (d < 0.12f) break;
                    vy = cc.isGrounded ? -1f : vy - 9.81f * dt;
                    Vector3 move = flat / d * Mathf.Min(speed * dt, d) + Vector3.up * vy * dt;
                    cc.Move(move);
                    steps++;
                    budget -= dt;
                    if (d < bestDist - 0.01f) { bestDist = d; sinceProgress = 0f; } else sinceProgress += dt;
                    if (budget <= 0f || sinceProgress > 0.8f)
                    {
                        ok = false;
                        detail = $"stuck_at_waypoint_{w}/{path.Count}_pos={pos.x:F1},{pos.y:F1},{pos.z:F1}_target={target.x:F1},{target.y:F1},{target.z:F1}";
                        break;
                    }
                }
            }
            if (ok)
            {
                Vector3 end = go.transform.position, goal = path[path.Count - 1];
                if (Mathf.Abs(end.y - goal.y) > 0.6f) { ok = false; detail = $"wrong_level_end_y={end.y:F2}_goal_y={goal.y:F2}"; }
                else detail = $"ok_steps={steps}_waypoints={path.Count}";
            }
            cc.enabled = false;
            Destroy(go);
            return ok;
        }

        private static long Key(int x, int z) => ((long)x << 32) ^ (uint)z;

        // Largest height change a walkable slope (up to the player's slope limit) allows between two neighbouring spots.
        private static float SlopeReach(int dx, int dz) => Mathf.Max(Step, Cell * Mathf.Sqrt(dx * dx + dz * dz) * Mathf.Tan(PlayerSlope * Mathf.Deg2Rad) + 0.02f);

        // A height change up to the step height is always fine; more is only fine on a continuous slope, i.e. when the ground
        // halfway between the two spots lies on the line between them (a ledge would put it at one end's height).
        private static bool Climbable(Vector3 a, Vector3 b)
        {
            float dy = Mathf.Abs(a.y - b.y);
            if (dy <= Step) return true;
            Vector3 mid = (a + b) / 2f;
            if (!Physics.Raycast(mid + Vector3.up * 0.6f, Vector3.down, out RaycastHit hit, 1.2f, ~0, QueryTriggerInteraction.Ignore)) return false;
            return Mathf.Abs(hit.point.y - mid.y) < 0.08f;
        }

        private static int Near(Dictionary<long, List<int>> byColumn, List<Spot> spots, int cx, int cz, float y, float reach)
        {
            if (!byColumn.TryGetValue(Key(cx, cz), out List<int> list)) return -1;
            int best = -1;
            float bestDy = reach;
            foreach (int s in list)
            {
                float dy = Mathf.Abs(spots[s].P.y - y);
                if (dy <= bestDy) { bestDy = dy; best = s; }
            }
            return best;
        }

        // The spot of room `ri` at that room's floor level nearest its centre (optionally only among reached spots).
        private static int Closest(List<Spot> spots, Room room, Vector3 floorOrigin, int ri, int[] reachedPrev = null)
        {
            Vector3 c = floorOrigin + new Vector3(room.Rect.X + room.Rect.W / 2f, 0f, room.Rect.Z + room.Rect.D / 2f);
            return ClosestTo(spots, c, ri, reachedPrev, float.PositiveInfinity);
        }

        private static int ClosestTo(List<Spot> spots, Vector3 c, int ri, int[] reachedPrev, float maxDistance)
        {
            int best = -1;
            float bestD = maxDistance * maxDistance;
            for (int i = 0; i < spots.Count; i++)
            {
                if (spots[i].Room != ri || Mathf.Abs(spots[i].P.y - c.y) > 0.3f) continue;
                if (reachedPrev != null && reachedPrev[i] == -2) continue;
                float d = (spots[i].P - c).sqrMagnitude;
                if (d < bestD) { bestD = d; best = i; }
            }
            return best;
        }
    }
}
