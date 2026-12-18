using System;

namespace ContainmentShift.ProcGen
{
    public sealed class ProcGenCalibration
    {
        public static ProcGenCalibration Default { get; } = new ProcGenCalibration(1, 2, 2);

        public ProcGenCalibration(int version, int coolantCatalogLimit, int solutionLimit)
        {
            if (version < 1) throw new ArgumentOutOfRangeException(nameof(version));
            if (coolantCatalogLimit < 1 || coolantCatalogLimit > 2)
                throw new ArgumentOutOfRangeException(nameof(coolantCatalogLimit));
            if (solutionLimit < 1 || solutionLimit > 2)
                throw new ArgumentOutOfRangeException(nameof(solutionLimit));
            Version = version;
            CoolantCatalogLimit = coolantCatalogLimit;
            SolutionLimit = solutionLimit;
        }

        public int Version { get; }
        public int CoolantCatalogLimit { get; }
        public int SolutionLimit { get; }
        public string Sha256 => ProfileIdentity.Hash(FormattableString.Invariant(
            $"CSCAL {Version}\ncoolant_catalog_limit:{CoolantCatalogLimit}\nsolution_limit:{SolutionLimit}\n"));

        // Endpoints come from the consumer's calibration and hard budgets. Integer interpolation is reproducible.
        public static int CatalogBreadth(int rating, int baseline, int limit) => Band(rating, baseline, limit);
        public static int ParameterRange(int rating, int minSpan, int maxSpan) => Band(rating, minSpan, maxSpan);
        public static int Count(int rating, int minimum, int budget) => Band(rating, minimum, budget);
        public static int OpportunityIntervalTicks(int rating, int slowInterval, int fastInterval)
        {
            if (fastInterval < 1) throw new ArgumentOutOfRangeException(nameof(fastInterval));
            return Band(10 - CheckRating(rating), fastInterval, slowInterval);
        }
        public static int EligibleVariants(int rating, int baseline, int compatibleLimit) =>
            Band(rating, baseline, compatibleLimit);
        public static int Magnitude(int rating, int minimum, int safetyLimit) => Band(rating, minimum, safetyLimit);
        public static int DistributionHalfWidth(int rating, int minWidth, int maxWidth) => Band(rating, minWidth, maxWidth);
        public static int DependencyEdges(int rating, int minimum, int budget) => Band(rating, minimum, budget);
        public static int ContextualChecks(int rating, int required, int budget) => Band(rating, required, budget);
        public static int GeneratedSlots(int rating, int minimum, int slotBudget) => Band(rating, minimum, slotBudget);

        private static int Band(int rating, int minimum, int maximum)
        {
            CheckRating(rating);
            if (minimum < 0 || maximum < minimum)
                throw new ArgumentException("Calibration endpoints must form a nonnegative range.");
            // Ease in, then round to the nearest whole unit. This never returns a probability.
            long increment = ((long)(maximum - minimum) * rating * rating + 50) / 100;
            return minimum + (int)increment;
        }

        private static int CheckRating(int rating) => rating >= 0 && rating <= 10
            ? rating : throw new ArgumentOutOfRangeException(nameof(rating));
    }

    public enum PreferenceCoverage { Deferred, Partial, Implemented }

    public static class ProcGenCoverage
    {
        public static PreferenceCoverage ForSetting(string id)
        {
            if (id == "fluid_variation" || id == "engineering_solutions" || id == "alternative_completion")
                return PreferenceCoverage.Partial;
            foreach (var setting in ProcGenSettings.All)
                if (setting.Id == id)
                    return PreferenceCoverage.Deferred;
            throw new ArgumentException("Unknown setting ID.", nameof(id));
        }
    }
}
