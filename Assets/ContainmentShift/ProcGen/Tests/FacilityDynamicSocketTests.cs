using System;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public sealed class FacilityDynamicSocketTests
    {
        [Test]
        public void GeneratedSocketsAreStableAndReserveAccess()
        {
            var catalog = DefaultCatalog.Create();
            int totalProps = 0;
            foreach (string archetype in new[] { "pump_annex", "research_wing", "deep_plant" })
                for (ulong seed = 0; seed < 40; seed++)
                {
                    var layout = FacilityGenerator.Generate(catalog, archetype, seed).Layout;
                    ulong manifest = Manifest.Hash(layout);
                    var doors = FacilityDynamicSockets.Doors(layout);
                    var props = FacilityDynamicSockets.Props(layout, 4);
                    Assert.That(doors.Count, Is.EqualTo(layout.Connections.Count(c => c.Kind == ConnectionKind.Door)));
                    Assert.That(doors.Select(d => d.Id).Distinct().Count(), Is.EqualTo(doors.Count));
                    Assert.That(props.Select(p => p.Id), Is.EqualTo(FacilityDynamicSockets.Props(layout, 4).Select(p => p.Id)));
                    Assert.That(props.Select(p => p.Room).Distinct().Count(), Is.EqualTo(props.Count));
                    foreach (var prop in props)
                    {
                        var room = layout.Rooms[prop.Room];
                        var anchors = new List<int>();
                        var protectedCells = new HashSet<int>();
                        FacilityGenerator.DoorCells(layout, room, anchors, protectedCells);
                        anchors.AddRange(layout.Items.Where(i => i.Room == room.Id && i.Kind != ItemKind.Hazard)
                            .Select(i => i.AccessZ * room.Rect.W + i.AccessX));
                        int cell = (int)(prop.Z - room.Rect.Z) * room.Rect.W + (int)(prop.X - room.Rect.X);
                        var reserved = (byte[])room.Cells.Clone();
                        Assert.That(reserved[cell], Is.EqualTo(Cell.Free));
                        Assert.That(protectedCells.Contains(cell), Is.False);
                        Assert.That(anchors.Contains(cell), Is.False);
                        reserved[cell] = Cell.Equipment;
                        Assert.That(FacilityGenerator.AnchorsConnected(reserved, room.Rect.W, room.Rect.D, anchors), Is.True);
                    }
                    totalProps += props.Count;
                    Assert.That(Manifest.Hash(layout), Is.EqualTo(manifest));
                }
            Assert.That(totalProps, Is.GreaterThan(0));
        }
    }
}
