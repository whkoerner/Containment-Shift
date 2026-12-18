using System.Collections.Generic;
using System.Numerics;
using NUnit.Framework;

namespace ContainmentShift.Grab.Tests
{
    /// <summary>Logic tests for the host-side grab lease and motion math. These do not exercise Unity physics.</summary>
    public class GrabModelTests
    {
        private static GrabRequest Req(ulong sender, uint rev, float distance = 1f, bool clear = true, bool holdsOther = false) =>
            new GrabRequest { Sender = sender, ExpectedRevision = rev, SenderKnown = true, Distance = distance, LineClear = clear, SenderHoldsOther = holdsOther };

        private static GrabLease Lease(float mass = 2f) => new GrabLease(GrabSettings.Default(mass));

        [Test]
        public void GrabSetsHolderAndBumpsRevision()
        {
            var l = Lease();
            Assert.AreEqual(GrabResult.Accepted, l.TryGrab(Req(1, 0), 0));
            Assert.AreEqual(1UL, l.Holder);
            Assert.AreEqual(1u, l.Revision);
        }

        [Test]
        public void SecondGrabberIsRejectedAndHolderUnchanged()
        {
            var l = Lease();
            l.TryGrab(Req(1, 0), 0);
            Assert.AreEqual(GrabResult.AlreadyHeld, l.TryGrab(Req(2, 1), 0));
            Assert.AreEqual(1UL, l.Holder);
            Assert.AreEqual(1u, l.Revision);
        }

        [Test]
        public void DuplicateGrabByHolderIsRejected()
        {
            var l = Lease();
            l.TryGrab(Req(1, 0), 0);
            Assert.AreEqual(GrabResult.AlreadyHolder, l.TryGrab(Req(1, 1), 0));
            Assert.AreEqual(1u, l.Revision);
        }

        [Test]
        public void StaleGrabIsRejected()
        {
            var l = Lease();
            l.TryGrab(Req(1, 0), 0);
            l.TryRelease(1, 1, false, 1);
            Assert.AreEqual(GrabResult.StaleRevision, l.TryGrab(Req(2, 0), 5));
            Assert.AreEqual(GrabLease.NoHolder, l.Holder);
        }

        [Test]
        public void UnknownSenderRangeObstructionWeightAndEligibilityAreRejected()
        {
            var l = Lease();
            var unknown = Req(1, 0); unknown.SenderKnown = false;
            Assert.AreEqual(GrabResult.UnknownSender, l.TryGrab(unknown, 0));
            Assert.AreEqual(GrabResult.OutOfRange, l.TryGrab(Req(1, 0, 3.6f), 0));
            Assert.AreEqual(GrabResult.OutOfRange, l.TryGrab(Req(1, 0, float.NaN), 0));
            Assert.AreEqual(GrabResult.Obstructed, l.TryGrab(Req(1, 0, 1f, false), 0));
            Assert.AreEqual(GrabResult.TooHeavy, Lease(40f).TryGrab(Req(1, 0), 0));
            var s = GrabSettings.Default(2f); s.Eligible = false;
            Assert.AreEqual(GrabResult.NotEligible, new GrabLease(s).TryGrab(Req(1, 0), 0));
            Assert.AreEqual(0u, l.Revision);
        }

        [Test]
        public void InRangeWithToleranceIsAccepted()
        {
            Assert.AreEqual(GrabResult.Accepted, Lease().TryGrab(Req(1, 0, 3.4f), 0));
        }

        [Test]
        public void OnePlayerHoldsOneObject()
        {
            Assert.AreEqual(GrabResult.HoldingOther, Lease().TryGrab(Req(1, 0, 1f, true, true), 0));
        }

        [Test]
        public void OnlyHolderMayReleaseOrThrow()
        {
            var l = Lease();
            l.TryGrab(Req(1, 0), 0);
            Assert.AreEqual(GrabResult.NotHolder, l.TryRelease(2, 1, false, 1));
            Assert.AreEqual(GrabResult.NotHolder, l.TryRelease(2, 1, true, 1));
            Assert.AreEqual(GrabResult.StaleRevision, l.TryRelease(1, 0, false, 1));
            Assert.AreEqual(1UL, l.Holder);
            Assert.AreEqual(GrabResult.Accepted, l.TryRelease(1, 1, true, 1));
            Assert.AreEqual(ReleaseReason.Thrown, l.LastReleaseReason);
            Assert.AreEqual(2u, l.Revision);
            Assert.AreEqual(GrabResult.NotHolder, l.TryRelease(1, 2, false, 2));
        }

        [Test]
        public void RegrabCooldown()
        {
            var l = Lease();
            l.TryGrab(Req(1, 0), 0);
            l.TryRelease(1, 1, false, 10);
            Assert.AreEqual(GrabResult.TooSoon, l.TryGrab(Req(2, 2), 10.05));
            Assert.AreEqual(GrabResult.Accepted, l.TryGrab(Req(2, 2), 10.2));
        }

        [Test]
        public void DisconnectReleasesAndRevisionAdvances()
        {
            var l = Lease();
            l.TryGrab(Req(7, 0), 0);
            Assert.IsTrue(l.ForceRelease(ReleaseReason.Disconnected, 1));
            Assert.AreEqual(GrabLease.NoHolder, l.Holder);
            Assert.AreEqual(2u, l.Revision);
            Assert.AreEqual(ReleaseReason.Disconnected, l.LastReleaseReason);
            Assert.IsFalse(l.ForceRelease(ReleaseReason.Disconnected, 2));
            Assert.AreEqual(2u, l.Revision);
        }

        [Test]
        public void ResetClearsEverything()
        {
            var l = Lease();
            l.TryGrab(Req(1, 0), 0);
            l.Reset();
            Assert.AreEqual(GrabLease.NoHolder, l.Holder);
            Assert.AreEqual(0u, l.Revision);
            Assert.AreEqual(GrabResult.Accepted, l.TryGrab(Req(2, 0), 0));
        }

        [Test]
        public void SameFrameContestHasExactlyOneWinnerLowestIdFirst()
        {
            var l = Lease();
            var batch = new List<GrabRequest> { Req(5, 0), Req(3, 0), Req(9, 0) };
            var outcomes = new List<KeyValuePair<GrabRequest, GrabResult>>();
            GrabArbiter.Resolve(l, batch, 0, outcomes);
            int accepted = 0;
            foreach (var o in outcomes) if (o.Value == GrabResult.Accepted) accepted++;
            Assert.AreEqual(1, accepted);
            Assert.AreEqual(3UL, l.Holder);
            Assert.AreEqual(1u, l.Revision);
            Assert.AreEqual(0, batch.Count);
            Assert.AreEqual(GrabResult.AlreadyHeld, outcomes[1].Value);
            Assert.AreEqual(GrabResult.AlreadyHeld, outcomes[2].Value);
        }

        [Test]
        public void ThousandRandomRequestsNeverProduceTwoHolders()
        {
            var l = Lease();
            var rng = new System.Random(1234);
            uint lastRev = 0;
            for (int i = 0; i < 1000; i++)
            {
                ulong sender = (ulong)rng.Next(0, 4);
                uint rev = rng.Next(0, 4) == 0 ? (uint)rng.Next(0, 5) : l.Revision;
                ulong before = l.Holder;
                double now = i * 0.05;
                switch (rng.Next(0, 4))
                {
                    case 0: l.TryGrab(Req(sender, rev), now); break;
                    case 1: l.TryRelease(sender, rev, false, now); break;
                    case 2: l.TryRelease(sender, rev, true, now); break;
                    default: if (rng.Next(0, 10) == 0) l.ForceRelease(ReleaseReason.Disconnected, now); break;
                }
                Assert.IsTrue(l.Revision == lastRev || l.Revision == lastRev + 1, "revision moves by at most one per request");
                if (l.Revision == lastRev) Assert.AreEqual(before, l.Holder, "holder changes only with the revision");
                if (before != GrabLease.NoHolder && l.Holder != GrabLease.NoHolder) Assert.AreEqual(before, l.Holder, "no direct hand-over");
                lastRev = l.Revision;
            }
        }

        [Test]
        public void AimMustComeFromHolderAndBeUnitLength()
        {
            var l = Lease();
            l.TryGrab(Req(1, 0), 0);
            Assert.AreEqual(GrabResult.Accepted, l.CheckAim(1, 1, new Vector3(0, 0, 1)));
            Assert.AreEqual(GrabResult.NotHolder, l.CheckAim(2, 1, new Vector3(0, 0, 1)));
            Assert.AreEqual(GrabResult.StaleRevision, l.CheckAim(1, 0, new Vector3(0, 0, 1)));
            Assert.AreEqual(GrabResult.InvalidAim, l.CheckAim(1, 1, new Vector3(0, 0, 50)));
            Assert.AreEqual(GrabResult.InvalidAim, l.CheckAim(1, 1, new Vector3(float.NaN, 0, 1)));
            Assert.AreEqual(GrabResult.InvalidAim, l.CheckAim(1, 1, Vector3.Zero));
        }

        [Test]
        public void HoldVelocityIsBoundedAndSlowerForHeavierObjects()
        {
            var s = GrabMotionSettings.Default;
            Vector3 far = new Vector3(100, 0, 0);
            float light = GrabMotion.HoldVelocity(Vector3.Zero, far, 2f, s).Length();
            float heavy = GrabMotion.HoldVelocity(Vector3.Zero, far, 20f, s).Length();
            Assert.AreEqual(s.BaseHoldSpeed, light, 1e-4);
            Assert.Less(heavy, light);
            Assert.GreaterOrEqual(heavy, s.BaseHoldSpeed * s.MinSpeedFactor - 1e-4);
            Assert.AreEqual(Vector3.Zero, GrabMotion.HoldVelocity(Vector3.Zero, new Vector3(float.NaN, 0, 0), 2f, s));
            Vector3 near = GrabMotion.HoldVelocity(Vector3.Zero, new Vector3(0.1f, 0, 0), 2f, s);
            Assert.AreEqual(0.1f / s.ResponseSeconds, near.X, 1e-3);
        }

        [Test]
        public void ThrowIsBoundedAndIgnoresClientMagnitude()
        {
            var s = GrabMotionSettings.Default;
            Vector3 v = GrabMotion.ThrowVelocity(new Vector3(0, 0, 1), new Vector3(0, 0, 100), 0.5f, s);
            Assert.LessOrEqual(v.Length(), s.MaxThrowSpeed + 1e-4);
            Vector3 heavy = GrabMotion.ThrowVelocity(new Vector3(0, 0, 1), Vector3.Zero, 20f, s);
            Assert.AreEqual(s.ThrowImpulse / 20f, heavy.Length(), 1e-4);
            Vector3 bad = GrabMotion.ThrowVelocity(new Vector3(0, 0, 1000), Vector3.Zero, 2f, s);
            Assert.AreEqual(Vector3.Zero, bad);
        }

        [Test]
        public void LeashBreaksOnlyAfterSustainedSeparation()
        {
            var s = GrabMotionSettings.Default;
            float t = 0f;
            Assert.IsFalse(GrabMotion.LeashBroken(3f, 0.5f, ref t, s));
            Assert.IsFalse(GrabMotion.LeashBroken(1f, 0.5f, ref t, s));
            Assert.AreEqual(0f, t);
            Assert.IsFalse(GrabMotion.LeashBroken(3f, 0.5f, ref t, s));
            Assert.IsTrue(GrabMotion.LeashBroken(3f, 0.5f, ref t, s));
        }
    }
}
