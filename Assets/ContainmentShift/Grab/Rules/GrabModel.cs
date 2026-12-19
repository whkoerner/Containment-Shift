using System;
using System.Collections.Generic;
using System.Numerics;

namespace ContainmentShift.Grab
{
    /// <summary>Host's answer to a grab, release or throw request. Everything except Accepted is an explicit rejection.</summary>
    public enum GrabResult
    {
        Accepted,
        UnknownSender,     // sender has no player object on the host
        AlreadyHeld,       // someone else holds it (the contested-grab loser gets this)
        AlreadyHolder,     // duplicate grab by the current holder
        HoldingOther,      // sender already holds a different object (one object per player)
        StaleRevision,     // request was made against an older state
        TooSoon,           // regrab cooldown after a release
        OutOfRange,
        Obstructed,
        TooHeavy,          // over the solo lift limit (cooperative carrying is a later extension)
        NotEligible,
        NotHolder,         // release/throw/aim from a peer that does not hold it (unauthorized manipulation)
        InvalidAim,
    }

    /// <summary>Why a lease ended.</summary>
    public enum ReleaseReason { Released, Thrown, Disconnected, LostReach, Reset }

    /// <summary>Host-side tuning for one object. Plain values so the rules run without Unity.</summary>
    public struct GrabSettings
    {
        public float MaxReach;            // metres from the holder's eye to the object's nearest surface
        public float RangeTolerance;      // allowance for the host's slightly older copy of the player
        public float Mass;                // kg
        public float MaxLiftMass;         // kg; heavier objects are rejected as TooHeavy
        public double MinRegrabSeconds;   // after a release, before anyone may grab again
        public bool Eligible;

        public static GrabSettings Default(float mass) => new GrabSettings
        {
            MaxReach = 2.5f, RangeTolerance = 1f, Mass = mass, MaxLiftMass = 25f, MinRegrabSeconds = 0.1, Eligible = true,
        };
    }

    /// <summary>A grab request as the host sees it after measuring the sender's player against its own physics scene.</summary>
    public struct GrabRequest
    {
        public ulong Sender;
        public uint ExpectedRevision;
        public bool SenderKnown;
        public float Distance;
        public bool LineClear;
        public bool SenderHoldsOther;
    }

    /// <summary>
    /// The holder lease for one grabbable (P01-M03-T07..T09). Host-only. Revision increases by one on every
    /// accepted grab and every release of any kind, so every peer can order states and stale requests are refused.
    /// </summary>
    public sealed class GrabLease
    {
        public const ulong NoHolder = ulong.MaxValue;

        private readonly GrabSettings settings;
        private double lastReleaseTime = double.NegativeInfinity;

        public GrabLease(GrabSettings settings) { this.settings = settings; }

        public ulong Holder { get; private set; } = NoHolder;
        public uint Revision { get; private set; }
        public bool IsHeld => Holder != NoHolder;
        public ReleaseReason LastReleaseReason { get; private set; } = ReleaseReason.Reset;
        public GrabSettings Settings => settings;

        public GrabResult TryGrab(in GrabRequest r, double now)
        {
            if (!r.SenderKnown) return GrabResult.UnknownSender;
            if (Holder == r.Sender) return GrabResult.AlreadyHolder;
            if (IsHeld) return GrabResult.AlreadyHeld;
            if (r.SenderHoldsOther) return GrabResult.HoldingOther;
            if (r.ExpectedRevision != Revision) return GrabResult.StaleRevision;
            if (!settings.Eligible) return GrabResult.NotEligible;
            if (settings.Mass > settings.MaxLiftMass) return GrabResult.TooHeavy;
            if (now - lastReleaseTime < settings.MinRegrabSeconds) return GrabResult.TooSoon;
            if (!(r.Distance <= settings.MaxReach + settings.RangeTolerance)) return GrabResult.OutOfRange; // NaN counts as out of range
            if (!r.LineClear) return GrabResult.Obstructed;
            Holder = r.Sender;
            Revision++;
            return GrabResult.Accepted;
        }

        /// <summary>Release or throw requested by a peer. Only the holder, at the current revision.</summary>
        public GrabResult TryRelease(ulong sender, uint expectedRevision, bool thrown, double now)
        {
            if (!IsHeld || sender != Holder) return GrabResult.NotHolder;
            if (expectedRevision != Revision) return GrabResult.StaleRevision;
            End(thrown ? ReleaseReason.Thrown : ReleaseReason.Released, now);
            return GrabResult.Accepted;
        }

        /// <summary>Aim updates are accepted only from the holder at the current revision.</summary>
        public GrabResult CheckAim(ulong sender, uint expectedRevision, Vector3 aim)
        {
            if (!IsHeld || sender != Holder) return GrabResult.NotHolder;
            if (expectedRevision != Revision) return GrabResult.StaleRevision;
            return GrabMotion.ValidAim(aim) ? GrabResult.Accepted : GrabResult.InvalidAim;
        }

        /// <summary>Host-initiated release (holder disconnected, lost reach). Returns false if nobody held it.</summary>
        public bool ForceRelease(ReleaseReason reason, double now)
        {
            if (!IsHeld) return false;
            End(reason, now);
            return true;
        }

        /// <summary>Session restart: no holder, revision 0, no cooldown.</summary>
        public void Reset(uint revision = 0)
        {
            Holder = NoHolder;
            Revision = revision;
            lastReleaseTime = double.NegativeInfinity;
            LastReleaseReason = ReleaseReason.Reset;
        }

        private void End(ReleaseReason reason, double now)
        {
            Holder = NoHolder;
            Revision++;
            lastReleaseTime = now;
            LastReleaseReason = reason;
        }
    }

    /// <summary>
    /// Arbitration for grab requests that reach the host in the same host frame: lowest client id first, so the
    /// outcome does not depend on the order RPCs were dispatched. Requests that arrive in different frames are
    /// handled in arrival order (the earlier frame wins).
    /// </summary>
    public static class GrabArbiter
    {
        public static void Resolve(GrabLease lease, List<GrabRequest> sameFrame, double now, List<KeyValuePair<GrabRequest, GrabResult>> outcomes)
        {
            sameFrame.Sort((a, b) => a.Sender.CompareTo(b.Sender));
            for (int i = 0; i < sameFrame.Count; i++)
                outcomes.Add(new KeyValuePair<GrabRequest, GrabResult>(sameFrame[i], lease.TryGrab(sameFrame[i], now)));
            sameFrame.Clear();
        }
    }

    /// <summary>Host-side motion tuning shared by every grabbable.</summary>
    public struct GrabMotionSettings
    {
        public float HoldDistance;        // metres in front of the eye
        public float ResponseSeconds;     // time constant of the hold controller
        public float BaseHoldSpeed;       // m/s for light objects
        public float ReferenceMass;       // kg at or below which the base speed applies
        public float MinSpeedFactor;      // heaviest liftable objects still move at least this fraction
        public float ThrowImpulse;        // N*s; throw speed = impulse / mass
        public float MaxThrowSpeed;       // m/s
        public float MaxInheritedSpeed;   // m/s of carry velocity added to a throw
        public float LeashDistance;       // object further than this from its hold point...
        public float LeashSeconds;        // ...for this long is released (stuck behind geometry)

        public static GrabMotionSettings Default => new GrabMotionSettings
        {
            HoldDistance = 1.6f, ResponseSeconds = 0.08f, BaseHoldSpeed = 9f, ReferenceMass = 4f, MinSpeedFactor = 0.25f,
            ThrowImpulse = 36f, MaxThrowSpeed = 12f, MaxInheritedSpeed = 3f, LeashDistance = 2.5f, LeashSeconds = 0.75f,
        };
    }

    /// <summary>Pure motion math for held objects. The host feeds the result to the Rigidbody so collisions still apply.</summary>
    public static class GrabMotion
    {
        public static bool Finite(Vector3 v) => !(float.IsNaN(v.X) || float.IsNaN(v.Y) || float.IsNaN(v.Z) ||
                                                 float.IsInfinity(v.X) || float.IsInfinity(v.Y) || float.IsInfinity(v.Z));

        /// <summary>A usable aim direction: finite and roughly unit length (clients send normalized vectors).</summary>
        public static bool ValidAim(Vector3 aim) => Finite(aim) && aim.Length() > 0.5f && aim.Length() < 1.5f;

        public static Vector3 HoldTarget(Vector3 eye, Vector3 aim, float holdDistance) =>
            eye + Vector3.Normalize(aim) * holdDistance;

        public static float MaxHoldSpeed(float mass, in GrabMotionSettings s)
        {
            if (!(mass > 0f)) return 0f;
            float factor = Math.Min(1f, Math.Max(s.MinSpeedFactor, s.ReferenceMass / mass));
            return s.BaseHoldSpeed * factor;
        }

        /// <summary>Velocity that moves the object toward the target, bounded by mass. Never non-finite.</summary>
        public static Vector3 HoldVelocity(Vector3 position, Vector3 target, float mass, in GrabMotionSettings s)
        {
            Vector3 error = target - position;
            if (!Finite(error)) return Vector3.Zero;
            Vector3 v = error / Math.Max(1e-3f, s.ResponseSeconds);
            return ClampLength(v, MaxHoldSpeed(mass, s));
        }

        /// <summary>Throw velocity derived only from host-known values: aim, current carry velocity and mass.</summary>
        public static Vector3 ThrowVelocity(Vector3 aim, Vector3 carryVelocity, float mass, in GrabMotionSettings s)
        {
            if (!ValidAim(aim) || !(mass > 0f)) return ClampLength(Finite(carryVelocity) ? carryVelocity : Vector3.Zero, s.MaxInheritedSpeed);
            float speed = Math.Min(s.ThrowImpulse / mass, s.MaxThrowSpeed);
            Vector3 inherited = ClampLength(Finite(carryVelocity) ? carryVelocity : Vector3.Zero, s.MaxInheritedSpeed);
            return ClampLength(Vector3.Normalize(aim) * speed + inherited, s.MaxThrowSpeed);
        }

        public static Vector3 ClampLength(Vector3 v, float max)
        {
            if (!Finite(v)) return Vector3.Zero;
            float len = v.Length();
            return len > max && len > 0f ? v * (max / len) : v;
        }

        /// <summary>Tracks how long the object has been beyond the leash. Returns true when the lease should end.</summary>
        public static bool LeashBroken(float distanceFromHoldPoint, float dt, ref float secondsBeyond, in GrabMotionSettings s)
        {
            if (distanceFromHoldPoint > s.LeashDistance || float.IsNaN(distanceFromHoldPoint)) secondsBeyond += dt;
            else secondsBeyond = 0f;
            return secondsBeyond >= s.LeashSeconds;
        }
    }
}
