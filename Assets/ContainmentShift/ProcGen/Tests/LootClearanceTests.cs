using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public class LootClearanceTests
    {
        [Test]
        public void ResearchLab15RemainsTraversableWithScrapValveOnAisle()
        {
            var l = FacilityGenerator.Generate(DefaultCatalog.Create(), "research_wing", 0xA96860D51B3AA8F3UL).Layout;
            var room = l.Rooms[15];
            var item = l.Items.Single(t => t.Room == 15 && t.DefId == "scrap_valve");
            Assert.That(item.X, Is.EqualTo(4));
            Assert.That(item.Z, Is.EqualTo(3));
            Assert.That(l.Extraction, Is.EqualTo(19));
            // Walk from inside the south entrance to inside the east door.
            bool Connected(bool solid)
            {
                var q = new Queue<int>();
                var seen = new HashSet<int>();
                int w = room.Rect.W;
                q.Enqueue(2 + w * 6);
                while (q.Count > 0)
                {
                    int v = q.Dequeue();
                    int x = v % w, z = v / w;
                    if (!seen.Add(v) || Cell.Blocks(room.CellAt(x, z)) ||
                        (solid && item.X == x && item.Z == z)) continue;
                    if (x == 5 && z == 1) return true;
                    if (x > 0) q.Enqueue(v - 1);
                    if (x + 1 < w) q.Enqueue(v + 1);
                    if (z > 0) q.Enqueue(v - w);
                    if (z + 1 < room.Rect.D) q.Enqueue(v + w);
                }
                return false;
            }
            Assert.That(Connected(true), Is.False, "old solid loot must cut this route");
            Assert.That(Connected(PreviewCollision.Solid(item.Kind)), Is.True);
        }
    }
}
