using System;
using System.Diagnostics;
using System.Linq;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public sealed class CoolingTests
    {
        private static CoolingSimulation Training(bool leak = true) =>
            new CoolingSimulation(CoolingGraph.Training(), leak, (_, _) => true);

        private static CoolingCommandResult Apply(CoolingSimulation simulation, CoolingIntent intent)
        {
            CoolingSimulation.TryGetTargetKind(intent, out var node);
            return simulation.Apply(0, new CoolingCommand(intent, simulation.Graph.Nodes[node].Id,
                simulation.CommandRevision));
        }

        [Test]
        public void GraphHasTypedPathsAndRejectsBadBindings()
        {
            var first = CoolingGraph.Training();
            var second = CoolingGraph.Training(CoolingVariant.BypassExchanger);
            Assert.That(first.Links.Count(link => link.Kind == CoolingLinkKind.Power), Is.EqualTo(2));
            Assert.That(first.Links.Single(link => link.From == CoolingNodeKind.Bypass).To,
                Is.EqualTo(CoolingNodeKind.Exchanger));
            Assert.That(second.Links.Single(link => link.From == CoolingNodeKind.Bypass).To,
                Is.EqualTo(CoolingNodeKind.Reservoir));
            Assert.Throws<ArgumentException>(() => new CoolingGraph(first.Variant,
                first.Nodes.Values.Where(n => n.Kind != CoolingNodeKind.Valve)));
            Assert.Throws<ArgumentException>(() => new CoolingGraph(first.Variant,
                first.Nodes.Values.Concat(new[] { first.Nodes[CoolingNodeKind.Gauge] })));
            Assert.Throws<ArgumentOutOfRangeException>(() => new CoolingGraph((CoolingVariant)99, first.Nodes.Values));
        }

        [Test]
        public void CommandsValidateActorTargetAccessAndRevision()
        {
            var graph = CoolingGraph.Training();
            var simulation = new CoolingSimulation(graph, true, (id, _) => id == 7);
            string valve = graph.Nodes[CoolingNodeKind.Valve].Id;
            var command = new CoolingCommand(CoolingIntent.OpenBypass, valve, 0);
            Assert.That(simulation.Apply(ulong.MaxValue, command), Is.EqualTo(CoolingCommandResult.InvalidActor));
            Assert.That(simulation.Apply(7, new CoolingCommand(CoolingIntent.OpenBypass, "unknown", 0)),
                Is.EqualTo(CoolingCommandResult.WrongTarget));
            Assert.That(simulation.Apply(1, command), Is.EqualTo(CoolingCommandResult.Inaccessible));
            Assert.That(simulation.Apply(7, command), Is.EqualTo(CoolingCommandResult.Applied));
            Assert.That(simulation.Apply(7, command), Is.EqualTo(CoolingCommandResult.StaleRevision));
            Assert.That(simulation.Advance().Routing, Is.EqualTo(CoolantRouting.Bypass));
            Assert.That(simulation.Snapshot.Revision, Is.EqualTo(1));
        }

        [Test]
        public void BreakerValveAndPumpDriveGauge()
        {
            var sim = Training(false);
            Assert.That(sim.Advance().FlowMlPerTick, Is.EqualTo(300));
            Assert.That(Apply(sim, CoolingIntent.OpenBypass), Is.EqualTo(CoolingCommandResult.Applied));
            Assert.That(sim.Advance().FlowMlPerTick, Is.EqualTo(165));
            Assert.That(Apply(sim, CoolingIntent.Deenergize), Is.EqualTo(CoolingCommandResult.Applied));
            var stopped = sim.Advance();
            Assert.That(stopped.PumpPowered, Is.False);
            Assert.That(stopped.FlowMlPerTick, Is.Zero);
            Assert.That(stopped.Alarms.HasFlag(CoolingAlarm.NoPower), Is.True);
            Assert.That(Apply(sim, CoolingIntent.Energize), Is.EqualTo(CoolingCommandResult.Applied));
            Assert.That(sim.Advance().FlowMlPerTick, Is.EqualTo(165));
            Assert.That(Apply(sim, CoolingIntent.CloseValve), Is.EqualTo(CoolingCommandResult.Applied));
            Assert.That(sim.Advance().FlowMlPerTick, Is.Zero);
            Assert.That(sim.Snapshot.Alarms.HasFlag(CoolingAlarm.NoPower), Is.False);
        }

        [Test]
        public void LeakCausesATripAndBypassRecoversAfterReserveLevel()
        {
            var sim = Training();
            for (int i = 0; i < 100; i++) sim.Advance();
            Assert.That(sim.Snapshot.InventoryMl, Is.EqualTo(CoolingSimulation.ReserveMl));
            Assert.That(sim.Snapshot.Alarms.HasFlag(CoolingAlarm.Leak), Is.True);
            Assert.That(sim.Snapshot.ProcessTripped, Is.True);
            Assert.That(Apply(sim, CoolingIntent.ResetProcess), Is.EqualTo(CoolingCommandResult.Unsafe));
            Assert.That(Apply(sim, CoolingIntent.OpenBypass), Is.EqualTo(CoolingCommandResult.Applied));
            for (int i = 0; i < 30; i++) sim.Advance();
            Assert.That(Apply(sim, CoolingIntent.ResetProcess), Is.EqualTo(CoolingCommandResult.Applied));
            var recovered = sim.Advance();
            Assert.That(recovered.HasStableCooling, Is.True);
            Assert.That(recovered.MainDamaged, Is.True);
            Assert.That(recovered.InventoryMl, Is.EqualTo(CoolingSimulation.ReserveMl));
        }

        [Test]
        public void RepairRequiresAToolAndIsolationAndRestoresFullFlow()
        {
            var sim = Training();
            Assert.That(Apply(sim, CoolingIntent.PatchMain), Is.EqualTo(CoolingCommandResult.MissingTool));
            Assert.That(Apply(sim, CoolingIntent.CollectKit), Is.EqualTo(CoolingCommandResult.Applied));
            Assert.That(Apply(sim, CoolingIntent.PatchMain), Is.EqualTo(CoolingCommandResult.Unsafe));
            Assert.That(Apply(sim, CoolingIntent.CloseValve), Is.EqualTo(CoolingCommandResult.Applied));
            Assert.That(Apply(sim, CoolingIntent.PatchMain), Is.EqualTo(CoolingCommandResult.Applied));
            Assert.That(Apply(sim, CoolingIntent.CollectKit), Is.EqualTo(CoolingCommandResult.NoChange));
            Assert.That(Apply(sim, CoolingIntent.OpenMain), Is.EqualTo(CoolingCommandResult.Applied));
            Assert.That(sim.Advance().FlowMlPerTick, Is.EqualTo(300));
            Assert.That(sim.Snapshot.HasStableCooling, Is.True);
            Assert.That(sim.Snapshot.MainDamaged, Is.False);
        }

        [Test]
        public void ReplayAndConservationHoldAcrossOneMillionTicks()
        {
            var a = Training();
            var b = Training();
            var rng = new Rng(Seeds.Derive(0xfedd12345678abcdUL, "cooling/test-stress"));
            // Warm both models and JIT before measurement.
            a.Advance();
            b.Advance();
            var watch = Stopwatch.StartNew();
            for (int i = 0; i < 1_000_000; i++)
            {
                if (i % 37 == 0)
                {
                    var intent = (CoolingIntent)rng.Range(0, 8);
                    if (Apply(a, intent) != Apply(b, intent)) Assert.Fail("Command replay diverged");
                }
                var prior = a.Snapshot;
                var next = a.Advance();
                var repeat = b.Advance();
                if (next.InventoryMl + next.SpilledMl != CoolingSimulation.InitialInventoryMl ||
                    next.InventoryMl < CoolingSimulation.ReserveMl || next.FlowMlPerTick < 0 ||
                    next.StoredHeatJ < 0 || next.StoredHeatJ >= CoolingSimulation.TripHeatJ + 1200 ||
                    next.StoredHeatJ != prior.StoredHeatJ + next.HeatAddedJ - next.HeatRejectedJ)
                    Assert.Fail($"Mass or energy imbalance on tick {i}");
                if (next.Revision != repeat.Revision || next.Tick != repeat.Tick || next.Routing != repeat.Routing ||
                    next.Alarms != repeat.Alarms || next.StoredHeatJ != repeat.StoredHeatJ ||
                    next.FlowMlPerTick != repeat.FlowMlPerTick || next.InventoryMl != repeat.InventoryMl ||
                    next.HasRepairKit != repeat.HasRepairKit || next.MainDamaged != repeat.MainDamaged)
                    Assert.Fail($"Simulation replay diverged on tick {i}");
            }
            Console.WriteLine($"Two independent simulations x 1,000,000 ticks in {watch.ElapsedMilliseconds} ms");
        }

        [Test]
        public void MissionReportsBlockedExtractionInaccessibleControlsAndOptionalMissingTool()
        {
            var layout = FixtureLayout();
            var preferences = ProcGenProfileTests.Default();
            var graph = CoolingGraph.Training();
            var cal = ProcGenCalibration.Default;
            Assert.That(CoolingMissionPlanner.TryPlan(layout, graph, preferences, cal, out var mission, out var checks),
                Is.EqualTo(CoolingPlanIssue.None));
            Assert.That(mission.VerifiedRoutes.Count, Is.EqualTo(2));
            Assert.That(checks.All(check => check.Ticks <= CoolingMissionPlanner.MaxProofTicks), Is.True);
            Assert.That(CoolingMissionPlanner.TryPlan(layout, graph, preferences.WithRating("engineering_solutions", 0),
                cal, out mission, out _), Is.EqualTo(CoolingPlanIssue.None));
            Assert.That(mission.VerifiedRoutes.Count, Is.EqualTo(1));

            var noKit = new CoolingGraph(graph.Variant, graph.Nodes.Values.Where(n => n.Kind != CoolingNodeKind.RepairKit));
            Assert.That(CoolingMissionPlanner.TryPlan(layout, noKit, preferences, cal, out mission, out checks),
                Is.EqualTo(CoolingPlanIssue.None));
            Assert.That(checks.Single(check => check.Route == CoolingRoute.PatchMain).Issue, Is.EqualTo(CoolingPlanIssue.MissingTool));
            Assert.That(mission.VerifiedRoutes.Single(), Is.EqualTo(CoolingRoute.BypassMain));

            var lockedGauge = new CoolingGraph(graph.Variant, graph.Nodes.Values.Select(n =>
                n.Kind == CoolingNodeKind.Gauge ? new CoolingNode(n.Kind, n.Id, 99) : n));
            Assert.That(CoolingMissionPlanner.TryPlan(layout, lockedGauge, preferences, cal, out _, out _),
                Is.EqualTo(CoolingPlanIssue.InaccessibleEquipment));
            Assert.That(CoolingMissionPlanner.TryPlan(layout, graph, preferences, cal, out _, out _, _ => false),
                Is.EqualTo(CoolingPlanIssue.BlockedExtraction));

            var sim = new CoolingSimulation(graph, true, (_, _) => true);
            Assert.That(mission.CanExtract(1, sim.Advance()), Is.False);
            Assert.That(Apply(sim, CoolingIntent.OpenBypass), Is.EqualTo(CoolingCommandResult.Applied));
            var cooled = sim.Advance();
            Assert.That(mission.CanExtract(0, cooled), Is.False);
            var record = mission.CaptureOutcome(1, cooled).ToCanonicalRecord();
            var restored = CoolingOutcome.ParseRecord(record);
            Assert.That(restored.MainStillDamaged, Is.True);
            Assert.That(restored.SpilledMl, Is.EqualTo(cooled.SpilledMl));
            Assert.That(restored.ToCanonicalRecord(), Is.EqualTo(record));
            Assert.Throws<FormatException>(() => CoolingOutcome.ParseRecord("CSCOOL 1 1 999999"));
            Assert.Throws<FormatException>(() => CoolingOutcome.ParseRecord("CSCOOL 2 1 220"));
        }

        [Test]
        public void GeneratedCoolingBindsStableEquipmentAndIsolatesUnrelatedRatings()
        {
            var owner = ProcGenProfileTests.Default();
            var alternative = owner.WithRating("enemy_population", 10).WithRating("item_characteristics", 0);
            var cal = ProcGenCalibration.Default;
            var catalog = DefaultCatalog.Create();
            int bound = 0, alternateVariant = 0, twoRoutes = 0;
            var clock = Stopwatch.StartNew();
            for (int i = 0; i < 1000; i++)
            {
                ulong seed = SeedTree.Facility(SeedTree.Region(1729, -2, 4), (ulong)i);
                var result = FacilityGenerator.Generate(catalog, "pump_annex", seed);
                Assert.That(result.Layout, Is.Not.Null);
                var layout = result.Layout;
                ulong hash = Manifest.Hash(layout);
                var issue = CoolingMissionPlanner.TryBind(layout, owner, cal, out var graph);
                if (issue == CoolingPlanIssue.MissingEquipment) continue;
                Assert.That(issue, Is.EqualTo(CoolingPlanIssue.None));
                bound++;
                Assert.That(CoolingMissionPlanner.TryBind(layout, alternative, cal, out var repeat), Is.EqualTo(issue));
                Assert.That(graph.Variant, Is.EqualTo(repeat.Variant));
                Assert.That(graph.Nodes.Select(pair => pair.Value.Id), Is.EqualTo(repeat.Nodes.Select(pair => pair.Value.Id)));
                Assert.That(CoolingMissionPlanner.TryBind(layout, owner.WithRating("fluid_variation", 0), cal,
                    out var baseline), Is.EqualTo(issue));
                Assert.That(baseline.Variant, Is.EqualTo(CoolingVariant.SingleExchanger));
                if (graph.Variant == CoolingVariant.BypassExchanger) alternateVariant++;
                Assert.That(CoolingMissionPlanner.TryPlan(layout, graph, owner, cal, out var mission, out var checks),
                    Is.EqualTo(CoolingPlanIssue.None));
                if (mission.VerifiedRoutes.Count == 2) twoRoutes++;
                Assert.That(checks.All(c => c.Ticks <= CoolingMissionPlanner.MaxProofTicks), Is.True);
                Assert.That(Manifest.Hash(layout), Is.EqualTo(hash));
            }
            Assert.That(bound, Is.GreaterThan(50));
            Assert.That(alternateVariant, Is.GreaterThan(0));
            Assert.That(twoRoutes, Is.GreaterThan(0));
            Console.WriteLine($"1,000 seeds in {clock.ElapsedMilliseconds} ms, {bound} bound, " +
                $"{alternateVariant} independent bypass exchangers, {twoRoutes} dual plans");
        }

        private static FacilityLayout FixtureLayout()
        {
            var layout = new FacilityLayout { Entry = 0, Extraction = 1 };
            layout.Rooms.Add(new Room { Id = 0 });
            layout.Rooms.Add(new Room { Id = 1 });
            layout.Connections.Add(new Connection { A = 0, B = 1, Kind = ConnectionKind.Door });
            return layout;
        }
    }
}
