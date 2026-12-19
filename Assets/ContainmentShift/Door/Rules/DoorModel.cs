using System;

namespace ContainmentShift.Door
{
    public enum DoorRequestResult : byte
    {
        Accepted = 0,
        InvalidInput,
        StaleRevision,
        TooSoon,
        OutOfRange,
        Obstructed,
    }

    /// <summary>
    /// Host-owned door state and the rules for changing it. Engine-free so it can be unit tested
    /// without Unity. The host calls <see cref="TryToggle"/> once per player request; clients never
    /// hold a model, they only render the replicated (IsOpen, Revision) pair.
    ///
    /// A request names the revision the player was looking at. Two players who press at the same
    /// moment both name revision N: the first is accepted (N -> N+1), the second is stale and is
    /// dropped, so the door changes once and no request can apply twice. Rejected requests never
    /// touch state or the cooldown.
    /// </summary>
    public sealed class DoorModel
    {
        private readonly double minToggleSeconds;
        private double lastAcceptedAt;
        private bool hasToggled;

        public DoorModel(bool startsOpen, double minToggleSeconds, uint startRevision = 0)
        {
            if (!IsFinite(minToggleSeconds) || minToggleSeconds < 0)
                throw new ArgumentOutOfRangeException(nameof(minToggleSeconds));
            this.minToggleSeconds = minToggleSeconds;
            IsOpen = startsOpen;
            Revision = startRevision;
        }

        public bool IsOpen { get; private set; }

        /// <summary>Increases by one per accepted toggle and wraps at uint.MaxValue; compare for equality only.</summary>
        public uint Revision { get; private set; }

        /// <param name="expectedRevision">Revision the requester last saw.</param>
        /// <param name="now">Host clock in seconds. If it ever moves backwards the cooldown re-anchors instead of locking the door.</param>
        /// <param name="distance">Host-measured distance from the requester's eye to the door's interaction point.</param>
        /// <param name="maxDistance">Largest accepted distance, including latency tolerance.</param>
        /// <param name="lineClear">Host-measured: nothing but this door or a player is on the segment.</param>
        public DoorRequestResult TryToggle(uint expectedRevision, double now, float distance, float maxDistance, bool lineClear)
        {
            if (!IsFinite(now) || !IsFinite(distance) || !IsFinite(maxDistance) || distance < 0f || maxDistance <= 0f)
                return DoorRequestResult.InvalidInput;

            if (expectedRevision != Revision) return DoorRequestResult.StaleRevision;

            if (hasToggled)
            {
                if (now < lastAcceptedAt) lastAcceptedAt = now;
                else if (now - lastAcceptedAt < minToggleSeconds) return DoorRequestResult.TooSoon;
            }

            if (distance > maxDistance) return DoorRequestResult.OutOfRange;
            if (!lineClear) return DoorRequestResult.Obstructed;

            IsOpen = !IsOpen;
            Revision = unchecked(Revision + 1u);
            lastAcceptedAt = now;
            hasToggled = true;
            return DoorRequestResult.Accepted;
        }

        private static bool IsFinite(double v) => !double.IsNaN(v) && !double.IsInfinity(v);
    }
}
