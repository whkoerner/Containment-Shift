using System;
using System.Collections.Generic;

namespace ContainmentShift.ProcGen
{
    /// <summary>
    /// Checks a finished layout using only the layout and catalog (no generator state), so a manifest received
    /// over the network or loaded from disk can be validated the same way. Each error starts with a stable code.
    /// </summary>
    public static class LayoutValidator
    {
        public static List<string> Validate(FacilityLayout L, ContentCatalog cat)
        {
            var e = new List<string>();
            FacilityArchetype fac = cat.Facility(L.Archetype);
            if (fac == null) { e.Add("archetype: unknown " + L.Archetype); return e; }
            int n = L.Rooms.Count;
            if (n == 0) { e.Add("rooms: none"); return e; }
            if (L.Entry < 0 || L.Entry >= n || L.Rooms[L.Entry].Role != RoomRole.Entry) e.Add("entry: missing or wrong role");
            if (L.Extraction < 0 || L.Extraction >= n || L.Rooms[L.Extraction].Role != RoomRole.Extraction) e.Add("extraction: missing or wrong role");
            if (e.Count > 0) return e;

            int half = fac.MaxExtentM / 2;
            for (int i = 0; i < n; i++)
            {
                Room r = L.Rooms[i];
                if (r.Id != i) e.Add("room: id mismatch at " + i);
                if (cat.Room(r.Archetype) == null) e.Add("room: unknown archetype " + r.Archetype);
                if (r.Rect.W < 2 || r.Rect.D < 2) e.Add("room: too small " + i);
                if (r.Rect.X < -half || r.Rect.Z < -half || r.Rect.MaxX > half || r.Rect.MaxZ > half) e.Add("bounds: room " + i + " outside footprint");
                if (r.CeilingDm < 22) e.Add("clearance: ceiling below 2.2 m in room " + i);
                if (r.Cells == null || r.Cells.Length != r.Rect.W * r.Rect.D) e.Add("cells: wrong size in room " + i);
                if (r.Floor < 0 || r.Floor >= L.FloorCount) e.Add("floor: room " + i + " on floor " + r.Floor + " of " + L.FloorCount);
            }
            if (e.Count > 0) return e;

            for (int i = 0; i < n; i++)
                for (int j = i + 1; j < n; j++)
                    if (L.Rooms[i].Floor == L.Rooms[j].Floor && L.Rooms[i].Rect.Overlaps(L.Rooms[j].Rect))
                        e.Add("overlap: rooms " + i + " and " + j + " on floor " + L.Rooms[i].Floor);

            foreach (Room r in L.Rooms)
            {
                if (r.Role != RoomRole.Stair || r.StairPartner < 0) continue;
                Room p = L.Rooms[r.StairPartner];
                if (p.StairPartner != r.Id || !p.Rect.Equals(r.Rect) || Math.Abs(p.Floor - r.Floor) != 1)
                    e.Add("stair: room " + r.Id + " and " + p.Id + " are not an aligned pair on adjacent floors");
            }

            foreach (Connection c in L.Connections)
            {
                if (c.A < 0 || c.B < 0 || c.A >= n || c.B >= n || c.A == c.B) { e.Add("connection: bad endpoints"); continue; }
                Room a = L.Rooms[c.A], b = L.Rooms[c.B];
                if (c.Kind == ConnectionKind.Stair)
                {
                    if (a.StairPartner != b.Id) e.Add("connection: stair link between non-partners " + c.A + "-" + c.B);
                    continue;
                }
                if (a.Floor != b.Floor) { e.Add("door: rooms on different floors " + c.A + "-" + c.B); continue; }
                if (!FacilityGenerator.SharedWall(a.Rect, b.Rect, out bool alongZ, out int line, out int lo, out int hi) || alongZ != c.AlongZ || line != c.Line)
                { e.Add("door: not on a shared wall " + c.A + "-" + c.B); continue; }
                if (c.Start < lo || c.Start + c.Width > hi) e.Add("door: opening outside the shared wall " + c.A + "-" + c.B);
                if (c.Kind == ConnectionKind.Door && c.Width < FacilityGenerator.DoorWidth) e.Add("clearance: door narrower than " + FacilityGenerator.DoorWidth + " m " + c.A + "-" + c.B);
            }
            for (int i = 0; i < L.Connections.Count; i++)
                for (int j = i + 1; j < L.Connections.Count; j++)
                {
                    Connection p = L.Connections[i], q = L.Connections[j];
                    if (p.Kind == ConnectionKind.Stair || q.Kind == ConnectionKind.Stair || p.AlongZ != q.AlongZ || p.Line != q.Line) continue;
                    if (L.Rooms[p.A].Floor != L.Rooms[q.A].Floor) continue;
                    if (p.Start < q.Start + q.Width && q.Start < p.Start + p.Width) e.Add("door: openings overlap on one wall " + i + "/" + j);
                }

            int[] dist = FacilityGenerator.Distances(L, L.Entry);
            for (int i = 0; i < n; i++) if (dist[i] < 0) e.Add("connectivity: room " + i + " unreachable from entry");
            foreach (int o in L.ObjectiveRooms) if (o < 0 || o >= n || dist[o] < 0) e.Add("objective: room " + o + " unreachable");
            if (L.ObjectiveRooms.Count < fac.MinObjectives) e.Add("objective: only " + L.ObjectiveRooms.Count + " objectives");
            if (dist[L.Extraction] < 0) e.Add("extraction: unreachable");

            foreach (Room r in L.Rooms) CheckInterior(L, cat, r, e);
            return e;
        }

        private static void CheckInterior(FacilityLayout L, ContentCatalog cat, Room r, List<string> e)
        {
            int w = r.Rect.W, d = r.Rect.D;
            var doors = new List<int>();
            FacilityGenerator.DoorCells(L, r, doors, null);
            var anchors = new List<int>(doors);
            foreach (PlacedItem it in L.Items)
            {
                if (it.Room != r.Id) continue;
                if (it.Kind == ItemKind.Hazard)
                {
                    HazardDef h = cat.Hazards.Find(x => x.Id == it.DefId);
                    string[] tags = cat.Room(r.Archetype).Tags;
                    bool sourced = h != null && Array.Exists(h.RequiresAnyTag, t => Array.IndexOf(tags, t) >= 0);
                    if (!sourced) e.Add("hazard: " + it.DefId + " in room " + r.Id + " has no source");
                    continue;
                }
                if (it.X < 0 || it.Z < 0 || it.X + it.W > w || it.Z + it.D > d) { e.Add("item: " + it.DefId + " outside room " + r.Id); continue; }
                if (it.AccessX < 0 || it.AccessZ < 0 || it.AccessX >= w || it.AccessZ >= d) { e.Add("item: access outside room " + r.Id); continue; }
                if (it.Kind == ItemKind.Equipment || (it.Kind == ItemKind.Objective && it.Parent < 0))
                    for (int z = it.Z; z < it.Z + it.D; z++)
                        for (int x = it.X; x < it.X + it.W; x++)
                            if (r.Cells[z * w + x] != Cell.Equipment) e.Add("item: " + it.DefId + " footprint not marked in room " + r.Id);
                anchors.Add(it.AccessZ * w + it.AccessX);
            }
            if (!FacilityGenerator.AnchorsConnected(r.Cells, w, d, anchors))
                e.Add("navigation: room " + r.Id + " (" + r.Archetype + ") has an unreachable door, item or access cell");
        }
    }
}
