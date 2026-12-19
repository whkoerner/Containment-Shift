using System;

namespace ContainmentShift.ProcGen
{
    public enum ShiftPhase : byte { Preparing, Active, Extracted, Failed }
    public enum ShiftMode : byte { Solo, Cooperative }
    public enum QuotaResult : byte { Pending, Met, Missed }

    /// <summary>Host-owned campaign state for a succession of engineering shifts in one session.</summary>
    public sealed class ShiftLifecycle
    {
        public const int TicksPerSecond = 10;
        public const int DefaultShiftTicks = 360 * TicksPerSecond;
        public const int ContractLength = 3;
        public const int ContractQuota = 250;

        readonly int shiftTicks;

        public ShiftLifecycle(ShiftMode mode, ShiftRun firstRun, int shiftTicks = DefaultShiftTicks)
        {
            if (shiftTicks <= 0) throw new ArgumentOutOfRangeException(nameof(shiftTicks));
            Mode = mode;
            Run = firstRun ?? throw new ArgumentNullException(nameof(firstRun));
            this.shiftTicks = shiftTicks;
            ShiftsRemaining = mode == ShiftMode.Cooperative ? ContractLength : 0;
            TicksRemaining = shiftTicks;
        }

        public ShiftMode Mode { get; }
        public ShiftRun Run { get; private set; }
        public ShiftPhase Phase { get; private set; }
        public int Number { get; private set; } = 1;
        public int TicksRemaining { get; private set; }
        public long BankedFlux { get; private set; }
        public int ShiftFlux { get; private set; }
        public int QuotaProgress { get; private set; }
        public int ShiftsRemaining { get; private set; }
        public QuotaResult Quota { get; private set; }

        // The adapter authenticates the host and confirms the crew is in the preparation area.
        public bool TryBegin(int expectedShift)
        {
            if (expectedShift != Number || Phase != ShiftPhase.Preparing) return false;
            Phase = ShiftPhase.Active;
            return true;
        }

        public void Tick()
        {
            if (Phase != ShiftPhase.Active) return;
            Run.Tick();
            if (--TicksRemaining == 0) Resolve(ShiftPhase.Failed, 0);
        }

        public CoolingCommandResult Operate(int expectedShift, CoolingIntent intent, long observedRevision)
        {
            return IsActive(expectedShift)
                ? Run.Operate(intent, observedRevision)
                : CoolingCommandResult.Inaccessible;
        }

        public bool IsActive(int expectedShift) => expectedShift == Number && Phase == ShiftPhase.Active;

        public bool TryExtract(int expectedShift, int room)
        {
            if (!IsActive(expectedShift) || !Run.TryExtract(room)) return false;
            var outcome = Run.Outcome.Value;
            const int spillCapacity = CoolingSimulation.InitialInventoryMl - CoolingSimulation.ReserveMl;
            int recoveryBonus = 25 * (spillCapacity - outcome.SpilledMl) / spillCapacity;
            Resolve(ShiftPhase.Extracted, 100 + (outcome.OptionalRepairComplete ? 50 : 0) + recoveryBonus);
            return true;
        }

        public bool TryPrepareNext(int expectedShift, Func<ShiftRun> createRun)
        {
            if (expectedShift != Number || (Phase != ShiftPhase.Extracted && Phase != ShiftPhase.Failed))
                return false;
            var next = createRun() ?? throw new InvalidOperationException("The next shift has no validated mission.");
            Run = next;
            Number++;
            Phase = ShiftPhase.Preparing;
            TicksRemaining = shiftTicks;
            ShiftFlux = 0;
            if (Mode == ShiftMode.Cooperative && ShiftsRemaining == 0)
            {
                ShiftsRemaining = ContractLength;
                QuotaProgress = 0;
                Quota = QuotaResult.Pending;
            }
            return true;
        }

        void Resolve(ShiftPhase result, int flux)
        {
            Phase = result;
            ShiftFlux = flux;
            BankedFlux += flux;
            if (Mode != ShiftMode.Cooperative) return;
            QuotaProgress += flux;
            if (--ShiftsRemaining == 0)
                Quota = QuotaProgress >= ContractQuota ? QuotaResult.Met : QuotaResult.Missed;
        }
    }
}
