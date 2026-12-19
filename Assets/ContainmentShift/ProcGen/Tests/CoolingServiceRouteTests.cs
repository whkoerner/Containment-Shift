using System;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public sealed class CoolingServiceRouteTests
    {
        [Test]
        public void PowerRoutingIgnoresWindowsAndFindsASeparateCrossingRoute()
        {
            FacilityLayout layout = Fixture();
            CoolingGraph graph = Graph();
            Assert.That(CoolingServiceRoutes.TryPlan(layout, graph, out var routes), Is.EqualTo(CoolingServiceRouteIssue.None));
            var power = routes.Single(r => r.Link.From == CoolingNodeKind.Breaker);
            Assert.That(power.Primary.Select(c => c.ToRoom), Is.EqualTo(new[] { 1, 3 }));
            Assert.That(power.Alternate.Select(c => c.ToRoom), Is.EqualTo(new[] { 2, 3 }));
            Assert.That(power.Alternate.Last().Kind, Is.EqualTo(ConnectionKind.Stair));
            Assert.That(power.From.Id, Is.EqualTo(graph.Nodes[CoolingNodeKind.Breaker].Id));

            layout.Connections.RemoveAll(c => c.A == 0 && c.B == 1);
            Assert.That(CoolingServiceRoutes.TryPlan(layout, graph, out routes), Is.EqualTo(CoolingServiceRouteIssue.None));
            power = routes.Single(r => r.Link.From == CoolingNodeKind.Breaker);
            Assert.That(power.Primary.Select(c => c.ToRoom), Is.EqualTo(new[] { 2, 3 }));
            Assert.That(power.Alternate, Is.Empty);

            layout.Connections.RemoveAll(c => c.A == 0 && c.B == 2);
            Assert.That(CoolingServiceRoutes.TryPlan(layout, graph, out routes), Is.EqualTo(CoolingServiceRouteIssue.NoServicePath));
            Assert.That(routes, Is.Empty);
            layout.Rooms.Add(layout.Rooms[0]);
            Assert.That(CoolingServiceRoutes.TryPlan(layout, graph, out routes), Is.EqualTo(CoolingServiceRouteIssue.InvalidLayout));
            Assert.That(routes, Is.Empty);
        }

        [Test]
        public void GeneratedRoutesMatchBoundPortsAndReplayAcrossManifests()
        {
            ContentCatalog catalog = DefaultCatalog.Create();
            var profile = ProcGenProfileTests.Default();
            var calibration = ProcGenCalibration.Default;
            int bound = 0;
            foreach (FacilityArchetype archetype in catalog.Facilities)
                for (int index = 0; index < 100; index++)
                {
                    ulong seed = SeedTree.Facility(SeedTree.Region(1, index - 500, 0), (ulong)index);
                    string replay = $"{archetype.Id} index {index} seed {Seeds.Hex(seed)}";
                    var result = FacilityGenerator.Generate(catalog, archetype.Id, seed);
                    Assert.That(result.Success, Is.True, replay);
                    var layout = result.Layout;
                    var bind = CoolingMissionPlanner.TryBind(layout, profile, calibration, out var graph);
                    if (bind == CoolingPlanIssue.MissingEquipment) continue;
                    Assert.That(bind, Is.EqualTo(CoolingPlanIssue.None), replay);
                    bound++;
                    string manifest = Manifest.Serialize(layout);
                    Assert.That(CoolingServiceRoutes.TryPlan(layout, graph, out var routes),
                        Is.EqualTo(CoolingServiceRouteIssue.None), replay);
                    Assert.That(routes.Select(r => (r.Link.From, r.Link.To, r.Link.Kind)),
                        Is.EqualTo(graph.Links.Select(link => (link.From, link.To, link.Kind))), replay);

                    Assert.That(Manifest.Serialize(layout), Is.EqualTo(manifest), replay);
                    var replayLayout = Manifest.Parse(manifest);
                    replayLayout.Connections.Reverse();
                    replayLayout.Environment["qa_decoration"] = "changed";
                    Assert.That(CoolingServiceRoutes.TryPlan(replayLayout, graph, out var repeated),
                        Is.EqualTo(CoolingServiceRouteIssue.None), replay);
                    Assert.That(Signature(repeated), Is.EqualTo(Signature(routes)), replay);
                    foreach (var route in routes)
                    {
                        VerifyPath(layout, route, route.Primary, replay);
                        if (route.Alternate.Count == 0) continue;
                        Assert.That(route.Link.Kind, Is.EqualTo(CoolingLinkKind.Power), replay);
                        VerifyPath(layout, route, route.Alternate, replay);
                        Assert.That(route.Primary.Select(RoomPair).Intersect(route.Alternate.Select(RoomPair)), Is.Empty, replay);
                    }
                }
            Assert.That(bound, Is.GreaterThan(0));
        }

        private static void VerifyPath(FacilityLayout layout, CoolingServiceRoute route,
            IReadOnlyList<ServiceCrossing> path, string replay)
        {
            var rooms = new HashSet<int> { route.From.Room };
            int current = route.From.Room;
            foreach (ServiceCrossing crossing in path)
            {
                Assert.That(crossing.FromRoom, Is.EqualTo(current), replay);
                Assert.That(rooms.Add(crossing.ToRoom), Is.True, replay);
                Assert.That(layout.Connections.Any(c => c.IsTraversable && c.Kind == crossing.Kind &&
                    c.AlongZ == crossing.AlongZ && c.Line == crossing.Line && c.Start == crossing.Start &&
                    c.Width == crossing.Width && (c.A == crossing.FromRoom && c.B == crossing.ToRoom ||
                        c.B == crossing.FromRoom && c.A == crossing.ToRoom)), Is.True, replay);
                current = crossing.ToRoom;
            }
            Assert.That(current, Is.EqualTo(route.To.Room), replay);
        }

        private static (int, int) RoomPair(ServiceCrossing c) =>
            (Math.Min(c.FromRoom, c.ToRoom), Math.Max(c.FromRoom, c.ToRoom));

        private static IEnumerable<(int, int, ConnectionKind, bool, int, int, int)> Signature(IEnumerable<CoolingServiceRoute> routes) =>
            routes.SelectMany(r => r.Primary.Concat(r.Alternate))
                .Select(c => (c.FromRoom, c.ToRoom, c.Kind, c.AlongZ, c.Line, c.Start, c.Width));

        private static CoolingGraph Graph() => new CoolingGraph(CoolingVariant.SingleExchanger,
            CoolingGraph.Training().Nodes.Values.Select(n => new CoolingNode(n.Kind, n.Id,
                n.Kind == CoolingNodeKind.Supply || n.Kind == CoolingNodeKind.Breaker ? 0 : 3)));

        private static FacilityLayout Fixture() => new FacilityLayout
        {
            Rooms = Enumerable.Range(0, 4).Select(id => new Room { Id = id }).ToList(),
            Connections = new List<Connection>
            {
                new Connection { A = 0, B = 3, Kind = ConnectionKind.Window },
                new Connection { A = 0, B = 2, Kind = ConnectionKind.Door },
                new Connection { A = 2, B = 3, Kind = ConnectionKind.Stair },
                new Connection { A = 0, B = 1, Kind = ConnectionKind.Door },
                new Connection { A = 1, B = 3, Kind = ConnectionKind.Door }
            }
        };
    }
}
