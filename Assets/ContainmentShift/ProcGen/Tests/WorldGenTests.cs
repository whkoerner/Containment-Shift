using System;
using System.Linq;
using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public sealed class WorldGenTests
    {
        [Test]
        public void RegistryUsesIndependentCatalogsAndAcceptsAnotherGameDefinition()
        {
            var registry = ContainmentShiftBiomes.CreateRegistry();
            var legacy = DefaultCatalog.Create();
            foreach (var facility in legacy.Facilities)
            {
                WorldBiome biome = registry.Get(facility.Id);
                Assert.AreEqual(legacy.Canonical(), biome.CreateCatalog().Canonical());
                biome.CreateCatalog().Rooms.Clear();
                Assert.AreEqual(legacy.Hash(), biome.CreateCatalog().Hash());
            }
            var independent = new WorldBiome("test_station", "1", () =>
            {
                ContentCatalog catalog = DefaultCatalog.Create();
                catalog.Facilities.RemoveRange(1, 2);
                catalog.Facilities[0].Id = "test_station";
                catalog.Version = "test-station-1";
                return catalog;
            });
            registry.Register(independent);
            Assert.IsTrue(FacilityGenerator.Generate(independent.CreateCatalog(), independent.Id, 123).Success);
            Assert.Throws<ArgumentException>(() => registry.Register(independent));
            Assert.AreEqual(3, DefaultCatalog.Create().Facilities.Count);
        }

        [Test]
        public void ExcavationReplaysAndAuthorsOverheadVolumesWithoutChangingCells()
        {
            const ulong seed = 1;
            var biome = ContainmentShiftBiomes.CreateRegistry().Get(ContainmentShiftBiomes.Excavation);
            var catalog = biome.CreateCatalog();
            var result = FacilityGenerator.Generate(catalog, biome.Id, seed);
            Assert.IsTrue(result.Success);
            var layout = result.Layout;
            string before = Manifest.Serialize(layout);
            Assert.AreEqual(3, layout.FloorCount);
            Assert.AreEqual(-1, layout.FloorDirection);
            Assert.IsEmpty(LayoutValidator.Validate(layout, catalog));
            Room chamber = layout.Rooms.First(room => room.Archetype == "drill_chamber");
            var (gantry, plenum) = LandmarkAssembly.DrillChamber(chamber, layout.FacilitySeed);
            Assert.IsFalse(LandmarkAssembly.Fits(chamber.Rect.W, chamber.CeilingDm / 10, chamber.Rect.D, gantry, plenum, false));
            Assert.IsTrue(LandmarkAssembly.Fits(chamber.Rect.W, chamber.CeilingDm / 10, chamber.Rect.D, gantry, plenum, true));
            Assert.IsFalse(LandmarkAssembly.Fits(chamber.Rect.W, chamber.CeilingDm / 10, chamber.Rect.D, gantry, gantry, true));
            Assert.IsFalse(LandmarkAssembly.Fits(chamber.Rect.W, 4, chamber.Rect.D, gantry, plenum, true));
            Assert.AreEqual(before, Manifest.Serialize(layout));
            Assert.AreEqual(before, Manifest.Serialize(FacilityGenerator.Generate(catalog, biome.Id, seed).Layout));
        }

        [Test]
        public void DamageReplaysOpeningAndVentilationRepairWithoutMutatingManifest()
        {
            var biome = ContainmentShiftBiomes.CreateRegistry().Get(ContainmentShiftBiomes.Excavation);
            FacilityLayout layout = FacilityGenerator.Generate(biome.CreateCatalog(), biome.Id, 1).Layout;
            string before = Manifest.Serialize(layout);
            var plan = FacilityDamagePlan.TryCreate(layout, "shaft_fan");
            Assert.IsNotNull(plan);
            var state = new FacilityDamage(plan);
            Assert.IsTrue(state.ReachableRooms().All(reachable => reachable));
            Assert.IsFalse(state.IsOpen(plan.Gate));
            Assert.IsTrue(state.Snapshot.VentilationAvailable);
            Assert.IsNotEmpty(plan.ServicePath);
            Assert.IsFalse(plan.ServicePath.Any(passage => passage.Id == plan.Gate.Id));
            Assert.AreEqual(DamageResult.UnknownComponent, state.SetBroken(0, "unknown", true));
            Assert.AreEqual(DamageResult.Applied, state.SetBroken(0, plan.Gate.Id, true));
            Assert.AreEqual(DamageResult.StaleRevision, state.SetBroken(0, plan.Gate.Id, true));
            Assert.AreEqual(DamageResult.Unchanged, state.SetBroken(1, plan.Gate.Id, true));
            Assert.AreEqual(DamageResult.CannotRepair, state.SetBroken(1, plan.Gate.Id, false));
            Assert.IsTrue(state.IsOpen(plan.Gate));
            Assert.AreEqual(DamageResult.Applied, state.SetBroken(1, plan.ServiceId, true));
            Assert.IsFalse(state.Snapshot.VentilationAvailable);
            Assert.IsTrue(state.ReachableRooms()[layout.Extraction]);
            Assert.AreEqual(DamageResult.Applied, state.SetBroken(2, plan.ServiceId, false));
            Assert.IsTrue(state.Snapshot.VentilationAvailable);
            Assert.AreEqual(3, state.Snapshot.Revision);
            Assert.AreEqual(before, Manifest.Serialize(layout));

            var replay = new FacilityDamage(FacilityDamagePlan.TryCreate(Manifest.Parse(before), "shaft_fan"));
            Assert.AreEqual(DamageResult.Applied, replay.SetBroken(0, state.Snapshot.GateId, true));
            Assert.AreEqual(DamageResult.Applied, replay.SetBroken(1, state.Snapshot.DuctId, true));
            Assert.AreEqual(DamageResult.Applied, replay.SetBroken(2, state.Snapshot.DuctId, false));
            Assert.AreEqual(state.Snapshot, replay.Snapshot);
        }

        [Test]
        public void WallMountRequiresClearOverheadBandAndExplicitRiser()
        {
            var layout = new FacilityLayout { FloorHeightM = 5 };
            layout.Rooms.Add(new Room { Id = 0, Rect = new GridRect(-3, -3, 3, 3), Cells = new byte[9],
                CeilingDm = 30 });
            layout.Rooms.Add(new Room { Id = 1, Rect = new GridRect(0, -3, 3, 3), Cells = new byte[9],
                CeilingDm = 28 });
            var connection = new Connection { A = 0, B = 1, Kind = ConnectionKind.Door,
                AlongZ = true, Line = 0, Start = -3, Width = 2 };
            var passage = new FacilityPassage(connection, 0);
            Assert.AreEqual(ServiceMountIssue.None, ServiceMounts.TryPlanAboveDoor(layout, passage, 4, out var mount));
            Assert.AreEqual(23, mount.BottomDm);
            Assert.AreEqual(-2, mount.Z);
            Assert.AreEqual(ServiceMountIssue.InsufficientHeadroom,
                ServiceMounts.TryPlanAboveDoor(layout, passage, 6, out _));
            layout.Rooms[1].Cells[0] = Cell.Column;
            Assert.AreEqual(ServiceMountIssue.ReservedGeometry, ServiceMounts.TryPlanAboveDoor(layout, passage, 4, out _));
            connection.Kind = ConnectionKind.Stair;
            Assert.AreEqual(ServiceMountIssue.NeedsRiser,
                ServiceMounts.TryPlanAboveDoor(layout, new FacilityPassage(connection, 0), 4, out _));
        }

        [Test]
        public void ResearchMissionReportsBlockedAndRecoverableAccessWithoutCoolant()
        {
            ContentCatalog catalog = DefaultCatalog.Create();
            FacilityLayout layout = Enumerable.Range(1, 32)
                .Select(index => FacilityGenerator.Generate(catalog, "research_wing", (ulong)index).Layout)
                .First(candidate => candidate != null && candidate.Items.Any(item => item.DefId == "server_rack"));
            Assert.AreEqual(ResearchMissionIssue.None, ResearchMissionEligibility.TryBind(layout, out var binding));
            Assert.AreEqual(layout.Extraction, binding.ExtractionRoom);
            Assert.AreEqual(ResearchMissionIssue.InaccessibleEquipment,
                ResearchMissionEligibility.TryBind(layout, out _, room => room == layout.Extraction));
            Assert.AreEqual(ResearchMissionIssue.BlockedExtraction,
                ResearchMissionEligibility.TryBind(layout, out _, room => room != layout.Extraction));
            Assert.AreEqual(ResearchMissionIssue.None, ResearchMissionEligibility.TryBind(layout, out var recovered));
            Assert.AreEqual(binding.RackId, recovered.RackId);
            layout.Items.RemoveAll(item => item.DefId == "server_rack");
            Assert.AreEqual(ResearchMissionIssue.MissingEquipment, ResearchMissionEligibility.TryBind(layout, out _));
        }
    }
}
