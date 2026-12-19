using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public class PatrolTests
    {
        [Test]
        public void ReplayDetectionLossAndReturn()
        {
            var brain=new PatrolBrain(new PatrolProfile(4,3,2,2,6),(0,0),(0,3));
            brain.Step((0,0),sound:(5,0));
            Assert.That(brain.Goal,Is.EqualTo((0,3)));
            brain.Step((0,1),sound:(4,1));
            Assert.That(brain.State,Is.EqualTo(AlertState.Investigate));
            brain.Step((1,1),(2,1),(3,1));
            Assert.That(brain.State,Is.EqualTo(AlertState.Pursue));
            Assert.That(brain.InContact,Is.True);
            brain.Step((1,1));
            Assert.That(brain.InContact,Is.False);
            Assert.That(brain.Goal,Is.EqualTo((2,1)));
            brain.Step((1,1));
            Assert.That(brain.State,Is.EqualTo(AlertState.Search));
            brain.Step((1,1));
            brain.Step((1,1));
            Assert.That(brain.State,Is.EqualTo(AlertState.Return));
            brain.Step((0,0));
            Assert.That(brain.State,Is.EqualTo(AlertState.Patrol));
        }

        [Test]
        public void PlaceholderFollowsGeneratedCellsAndRespectsBlockedRoutes()
        {
            var site=FacilityGenerator.Generate(DefaultCatalog.Create(),"pump_annex",
                SeedTree.Facility(SeedTree.Region(1,0,0),31)).Layout;
            var nav=new FieldPaths(site);
            var brain=new PatrolBrain(new PatrolProfile(),(-1,-6),(-7,-25));
            var p=(-1,-6);
            brain.Step(p);
            foreach(var next in nav.Route(p,brain.Goal))
            {
                p=next;
                brain.Step(p);
            }
            Assert.That(p,Is.EqualTo((-7,-25)));
            brain.Step(p,blocked:true);
            Assert.That(brain.State,Is.EqualTo(AlertState.Return));
            Assert.That(brain.Goal,Is.EqualTo((-1,-6)));
        }
    }
}
