using System;
using System.Linq;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public sealed class ShiftRunTests
    {
        [Test]
        public void GeneratedMissionsBindRealStationsAndRefuseRemoteOrStaleControls()
        {
            var profile = ProcGenProfileTests.Default();
            var catalog = DefaultCatalog.Create();
            int count = 0, repaired = 0, skipped = 0;
            for (ulong i = 0; i < 256; i++)
            {
                var seed = SeedTree.Facility(SeedTree.Region(1, 0, 0), i);
                var layout = FacilityGenerator.Generate(catalog, "pump_annex", seed).Layout;
                ulong hash = Manifest.Hash(layout);
                PlacedItem aim = null;
                var issue = ShiftRun.TryStart(layout, profile, item => item == aim, out var run);
                if (issue == CoolingPlanIssue.MissingEquipment)
                {
                    Assert.That(run, Is.Null);
                    skipped++;
                    continue;
                }
                Assert.That(issue, Is.EqualTo(CoolingPlanIssue.None));
                count++;
                var valve = run.Stations[CoolingNodeKind.Valve];
                var gauge = run.Stations[CoolingNodeKind.Gauge];
                Assert.That(valve.DefId, Is.EqualTo("valve_manifold"));
                Assert.That(gauge.DefId, Is.EqualTo("pressure_gauge"));
                Assert.That(run.Stations[CoolingNodeKind.MainLine], Is.SameAs(valve));
                Assert.That(run.Stations[CoolingNodeKind.Breaker].DefId, Is.EqualTo("breaker_panel"));
                Assert.That(run.Stations[CoolingNodeKind.Pump].DefId, Is.EqualTo("pump"));
                foreach (var station in run.Stations.Values.Distinct())
                {
                    var room = layout.Rooms[station.Room];
                    Assert.That(room.CellAt(station.AccessX, station.AccessZ), Is.EqualTo(Cell.Free));
                    CheckRoute(run, station.Room);
                }
                CheckRoute(run, layout.Extraction);
                Assert.That(run.TryExtract(layout.Extraction), Is.False);
                for (int t = 0; t < 70; t++) run.Tick();
                Assert.That(run.State.ProcessTripped, Is.True);
                var rev = run.State.Revision;
                aim = gauge;
                Assert.That(run.Operate(CoolingIntent.OpenBypass, rev), Is.EqualTo(CoolingCommandResult.Inaccessible));
                aim = valve;
                Assert.That(run.Operate(CoolingIntent.OpenBypass, rev), Is.EqualTo(CoolingCommandResult.Applied));
                Assert.That(run.Operate(CoolingIntent.OpenMain, rev), Is.EqualTo(CoolingCommandResult.StaleRevision));
                for (int t = 0; t < 30; t++) run.Tick();
                aim = gauge;
                Apply(run, CoolingIntent.ResetProcess);
                Assert.That(run.State.HasStableCooling, Is.True);
                Assert.That(run.TryExtract(layout.Entry), Is.False);

                // Kill power and try to leave before the next published tick.
                aim = run.Stations[CoolingNodeKind.Breaker];
                Assert.That(run.Operate(CoolingIntent.Deenergize, run.State.Revision), Is.EqualTo(CoolingCommandResult.Applied));
                Assert.That(run.TryExtract(layout.Extraction), Is.False);
                run.Tick();
                Apply(run, CoolingIntent.Energize);
                Assert.That(run.TryExtract(layout.Extraction), Is.True);
                Assert.That(run.Outcome.Value.MainStillDamaged, Is.True);
                long finalTick = run.State.Tick;
                run.Tick();
                Assert.That(run.State.Tick, Is.EqualTo(finalTick));
                Assert.That(run.Operate(CoolingIntent.Deenergize, run.State.Revision), Is.EqualTo(CoolingCommandResult.Inaccessible));
                Assert.That(run.TryExtract(layout.Extraction), Is.False);

                if (run.CanRepair)
                {
                    repaired++;
                    Assert.That(ShiftRun.TryStart(layout, profile, item => item == aim, out run), Is.EqualTo(CoolingPlanIssue.None));
                    Assert.That(run.Outcome, Is.Null);
                    Assert.That(run.State.Tick, Is.EqualTo(1));
                    aim = run.Stations[CoolingNodeKind.RepairKit];
                    Apply(run, CoolingIntent.CollectKit);
                    aim = valve;
                    Assert.That(run.Operate(CoolingIntent.PatchMain, run.State.Revision), Is.EqualTo(CoolingCommandResult.Unsafe));
                    Apply(run, CoolingIntent.CloseValve);
                    Apply(run, CoolingIntent.PatchMain);
                    Apply(run, CoolingIntent.OpenMain);
                    Assert.That(run.TryExtract(layout.Extraction), Is.True);
                    Assert.That(run.Outcome.Value.OptionalRepairComplete, Is.True);
                }
                Assert.That(Manifest.Hash(layout), Is.EqualTo(hash));
            }
            Console.WriteLine($"256 generated pump annexes. Bypass {count}, optional repairs {repaired}, equipment skips {skipped}.");
            Assert.That(count, Is.GreaterThan(0));
            Assert.That(repaired, Is.GreaterThan(0));
            Assert.That(skipped, Is.GreaterThan(0));
        }

        [Test]
        public void RoomSessionWalksEveryPortalAndRestartsWithoutLeakingState()
        {
            var profile = ProcGenProfileTests.Default();
            for (ulong index = 0; index < 64; index++)
            {
                var session = ShiftSession.Start(index, profile);
                Assert.That(session.Walk(-1), Is.False);
                Assert.That(session.Extract(), Is.False);
                for (int i = 0; i < 8; i++) session.Wait();
                foreach (var action in new[] { CoolingIntent.OpenBypass, CoolingIntent.ResetProcess })
                {
                    int room = session.Target(action);
                    if (room != session.Room)
                        Assert.That(session.Use(action), Is.EqualTo(CoolingCommandResult.Inaccessible));
                    WalkTo(session, room);
                    if (action == CoolingIntent.ResetProcess)
                        for (int i = 0; i < 5; i++) session.Wait();
                    Assert.That(session.Use(action), Is.EqualTo(CoolingCommandResult.Applied));
                }
                WalkTo(session, session.Exit);
                Assert.That(session.Extract(), Is.True);
                Assert.That(session.Walk(session.Neighbours.First()), Is.False);
                Assert.That(session.Extract(), Is.False);
                var replay = ShiftSession.Start(index, profile);
                Assert.That(replay.Seed, Is.EqualTo(session.Seed));
                Assert.That(replay.Outcome, Is.Null);
            }
        }

        private static void WalkTo(ShiftSession session, int target)
        {
            for (int i = 0; i < 128 && session.Room != target; i++)
                Assert.That(session.Walk(session.Next(target)), Is.True);
            Assert.That(session.Room, Is.EqualTo(target));
        }

        private static void Apply(ShiftRun run, CoolingIntent intent)
        {
            Assert.That(run.Operate(intent, run.State.Revision), Is.EqualTo(CoolingCommandResult.Applied));
            run.Tick();
        }

        private static void CheckRoute(ShiftRun run, int target)
        {
            int room = run.Layout.Entry;
            for (int step = 0; step < run.Layout.Rooms.Count && room != target; step++)
            {
                var edge = run.NextPortal(room, target);
                Assert.That(edge, Is.Not.Null);
                Assert.That(edge.IsTraversable, Is.True);
                room = edge.A == room ? edge.B : edge.A;
            }
            Assert.That(room, Is.EqualTo(target));
            Assert.That(run.NextPortal(room, target), Is.Null);
        }
    }
}
