using System;
using System.Linq;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public class FieldPathTests
    {
        [Test]
        public void Site31SpawnsReachStationsAndExtractionAroundPropSockets()
        {
            var layout=FacilityGenerator.Generate(DefaultCatalog.Create(),"pump_annex",
                SeedTree.Facility(SeedTree.Region(1,0,0),31)).Layout;
            Assert.That(layout.FacilitySeed,Is.EqualTo(0x666A5A7A22C32BCFUL));
            Assert.That(layout.FloorCount,Is.EqualTo(1));
            Assert.That(ShiftRun.TryStart(layout,ProcGenProfileTests.Default(),_=>true,out var run),
                Is.EqualTo(CoolingPlanIssue.None));
            Assert.That(run.CanRepair,Is.True);
            var nav=new FieldPaths(layout);
            var props=FacilityDynamicSockets.Props(layout,3);
            bool Blocked(int x,int z)=>props.Any(s=>s.X==x+.5f && s.Z==z+.5f);
            foreach(int x in new[]{-4,-2,1,3})
            {
                foreach(var item in run.Stations.Values.Distinct())
                {
                    var r=layout.Rooms[item.Room].Rect;
                    var path=nav.Route((x,0),(r.X+item.AccessX,r.Z+item.AccessZ),Blocked);
                    Assert.That(path,Is.Not.Null,item.DefId);
                    Assert.That(path.Any(p=>p.z == -5 && (p.x == -2 || p.x == -1)),Is.True);
                }
                Assert.That(nav.Route((x,0),(12,-21),Blocked),Is.Not.Null);
                Assert.That(nav.Route((x,0),(12,-21),(a,b)=>b == -5),Is.Null);
            }
            Assert.That(nav.Route((0,0),(-1,-27)),Is.Null,"valve body must stay solid");
        }
    }
}
