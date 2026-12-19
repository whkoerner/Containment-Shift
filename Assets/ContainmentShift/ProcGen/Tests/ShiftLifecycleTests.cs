using NUnit.Framework;

namespace ContainmentShift.ProcGen.Tests
{
    public sealed class ShiftLifecycleTests
    {
        [Test]
        public void TwoRepairsAndOneTimeoutResolveAQuotaWithoutDuplicateAwards()
        {
            var shift = new ShiftLifecycle(ShiftMode.Cooperative, CreateRun(), 180);
            var first = shift.Run;
            long startTick = first.State.Tick;
            shift.Tick();
            Assert.That(first.State.Tick, Is.EqualTo(startTick));
            Assert.That(shift.TryExtract(1, first.Layout.Extraction), Is.False);
            Assert.That(shift.Operate(1, CoolingIntent.CollectKit, 0), Is.EqualTo(CoolingCommandResult.Inaccessible));

            RepairAndExtract(shift);
            long bank = shift.BankedFlux;
            Assert.That(bank, Is.GreaterThanOrEqualTo(150));
            Assert.That(shift.TryExtract(1, first.Layout.Extraction), Is.False);
            Assert.That(shift.BankedFlux, Is.EqualTo(bank));
            Assert.That(shift.TryPrepareNext(1, CreateRun), Is.True);
            Assert.That(shift.Run, Is.Not.SameAs(first));
            Assert.That(shift.Run.State.MainDamaged, Is.True);
            Assert.That(shift.Run.State.HasRepairKit, Is.False);
            Assert.That(shift.TryBegin(1), Is.False);
            Assert.That(shift.TryBegin(2), Is.True);
            Assert.That(shift.Operate(1, CoolingIntent.CollectKit, 0), Is.EqualTo(CoolingCommandResult.Inaccessible));

            for (int i = 0; i < 181; i++) shift.Tick();
            Assert.That(shift.Phase, Is.EqualTo(ShiftPhase.Failed));
            Assert.That(shift.BankedFlux, Is.EqualTo(bank));
            Assert.That(shift.ShiftsRemaining, Is.EqualTo(1));
            Assert.That(shift.TryPrepareNext(2, CreateRun), Is.True);
            RepairAndExtract(shift);
            Assert.That(shift.Quota, Is.EqualTo(QuotaResult.Met));
            Assert.That(shift.QuotaProgress, Is.EqualTo(shift.BankedFlux));
            Assert.That(shift.ShiftsRemaining, Is.Zero);

            bank = shift.BankedFlux;
            Assert.That(shift.TryPrepareNext(3, CreateRun), Is.True);
            Assert.That(shift.Quota, Is.EqualTo(QuotaResult.Pending));
            Assert.That(shift.QuotaProgress, Is.Zero);
            Assert.That(shift.ShiftsRemaining, Is.EqualTo(ShiftLifecycle.ContractLength));
            Assert.That(shift.BankedFlux, Is.EqualTo(bank));
        }

        [Test]
        public void FailedContractAndSoloUseTheSameDeadlineWithDifferentQuotaRules()
        {
            foreach (var mode in new[] { ShiftMode.Solo, ShiftMode.Cooperative })
            {
                var shift = new ShiftLifecycle(mode, CreateRun(), 1);
                for (int i = 1; i <= 3; i++)
                {
                    Assert.That(shift.Number, Is.EqualTo(i));
                    Assert.That(shift.TryPrepareNext(i, CreateRun), Is.False);
                    Assert.That(shift.TryBegin(i), Is.True);
                    Assert.That(shift.TryBegin(i), Is.False);
                    shift.Tick();
                    Assert.That(shift.Phase, Is.EqualTo(ShiftPhase.Failed));
                    Assert.That(shift.TicksRemaining, Is.Zero);
                    Assert.That(shift.ShiftFlux, Is.Zero);
                    Assert.That(shift.BankedFlux, Is.Zero);
                    if (i < 3) Assert.That(shift.TryPrepareNext(i, CreateRun), Is.True);
                }
                Assert.That(shift.Quota, Is.EqualTo(mode == ShiftMode.Solo ? QuotaResult.Pending : QuotaResult.Missed));
            }
        }

        static ShiftRun CreateRun()
        {
            var layout = FacilityGenerator.Generate(DefaultCatalog.Create(), "pump_annex",
                SeedTree.Facility(SeedTree.Region(1, 0, 0), 31)).Layout;
            Assert.That(ShiftRun.TryStart(layout, ProcGenProfileTests.Default(), _ => true, out var run),
                Is.EqualTo(CoolingPlanIssue.None));
            Assert.That(run.CanRepair, Is.True);
            return run;
        }

        static void RepairAndExtract(ShiftLifecycle shift)
        {
            int current = shift.Number;
            Assert.That(shift.TryBegin(current), Is.True);
            for (int i = 0; i < 70; i++) shift.Tick();
            foreach (var action in new[] { CoolingIntent.CollectKit, CoolingIntent.CloseValve,
                CoolingIntent.PatchMain, CoolingIntent.OpenMain })
                Apply(shift, action);
            for (int i = 0; i < 30; i++) shift.Tick();
            Apply(shift, CoolingIntent.ResetProcess);
            Assert.That(shift.TryExtract(current, shift.Run.Layout.Entry), Is.False);
            Assert.That(shift.TryExtract(current, shift.Run.Layout.Extraction), Is.True);
            Assert.That(shift.Phase, Is.EqualTo(ShiftPhase.Extracted));
        }

        static void Apply(ShiftLifecycle shift, CoolingIntent action)
        {
            Assert.That(shift.Operate(shift.Number, action, shift.Run.State.Revision),
                Is.EqualTo(CoolingCommandResult.Applied));
            shift.Tick();
        }
    }
}
