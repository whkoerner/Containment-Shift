using System;
using NUnit.Framework;

namespace ContainmentShift.Door.Tests
{
    public class DoorModelTests
    {
        private const float Max = 3.5f;
        private const double Gap = 0.35;

        private static DoorRequestResult Press(DoorModel m, double now, float distance = 1f, bool clear = true, uint? rev = null) =>
            m.TryToggle(rev ?? m.Revision, now, distance, Max, clear);

        [Test] public void OpensThenClosesAndCountsRevisions()
        {
            var m = new DoorModel(false, Gap);
            Assert.AreEqual(DoorRequestResult.Accepted, Press(m, 10));
            Assert.IsTrue(m.IsOpen);
            Assert.AreEqual(1u, m.Revision);
            Assert.AreEqual(DoorRequestResult.Accepted, Press(m, 11));
            Assert.IsFalse(m.IsOpen);
            Assert.AreEqual(2u, m.Revision);
        }

        [Test] public void SimultaneousRequestsChangeTheDoorOnce()
        {
            var m = new DoorModel(false, Gap);
            Assert.AreEqual(DoorRequestResult.Accepted, m.TryToggle(0, 5.00, 1f, Max, true));
            Assert.AreEqual(DoorRequestResult.StaleRevision, m.TryToggle(0, 5.01, 1f, Max, true), "second player still saw revision 0");
            Assert.IsTrue(m.IsOpen);
            Assert.AreEqual(1u, m.Revision);
        }

        [Test] public void ReplayedRequestNeverAppliesTwice()
        {
            var m = new DoorModel(false, Gap);
            Assert.AreEqual(DoorRequestResult.Accepted, m.TryToggle(0, 1, 1f, Max, true));
            for (int i = 0; i < 100; i++)
                Assert.AreEqual(DoorRequestResult.StaleRevision, m.TryToggle(0, 2 + i, 1f, Max, true));
            Assert.AreEqual(1u, m.Revision);
        }

        [Test] public void CooldownBoundaryIsInclusive()
        {
            // 0.5 s and these timestamps are exact in binary, so the boundary is tested exactly.
            var m = new DoorModel(false, 0.5);
            Press(m, 100.0);
            Assert.AreEqual(DoorRequestResult.TooSoon, Press(m, 100.25));
            Assert.AreEqual(DoorRequestResult.TooSoon, Press(m, 100.4999999));
            Assert.AreEqual(DoorRequestResult.Accepted, Press(m, 100.5));
        }

        [Test] public void RangeIsInclusiveAndFarRequestsAreRejected()
        {
            var m = new DoorModel(false, Gap);
            Assert.AreEqual(DoorRequestResult.OutOfRange, Press(m, 1, distance: 3.51f));
            Assert.AreEqual(DoorRequestResult.Accepted, Press(m, 1, distance: Max));
        }

        [Test] public void ObstructedRequestIsRejectedWithoutSpendingCooldown()
        {
            var m = new DoorModel(false, Gap);
            Assert.AreEqual(DoorRequestResult.Obstructed, Press(m, 1, clear: false));
            Assert.AreEqual(0u, m.Revision);
            Assert.AreEqual(DoorRequestResult.Accepted, Press(m, 1.0001), "no cooldown after a rejection");
        }

        [Test] public void RejectedFarRequestCannotLockOutOthers()
        {
            var m = new DoorModel(false, Gap);
            for (int i = 0; i < 1000; i++) Press(m, 50 + i * 0.001, distance: 99f);
            Assert.AreEqual(DoorRequestResult.Accepted, Press(m, 51.1));
        }

        [Test] public void NonFiniteAndNegativeInputsAreRejectedAndChangeNothing()
        {
            var m = new DoorModel(true, Gap, startRevision: 7);
            float[] bad = { float.NaN, float.PositiveInfinity, float.NegativeInfinity, -0.01f };
            foreach (float d in bad)
                Assert.AreEqual(DoorRequestResult.InvalidInput, m.TryToggle(7, 1, d, Max, true), "distance " + d);
            Assert.AreEqual(DoorRequestResult.InvalidInput, m.TryToggle(7, double.NaN, 1f, Max, true));
            Assert.AreEqual(DoorRequestResult.InvalidInput, m.TryToggle(7, double.PositiveInfinity, 1f, Max, true));
            Assert.AreEqual(DoorRequestResult.InvalidInput, m.TryToggle(7, 1, 1f, float.NaN, true));
            Assert.AreEqual(DoorRequestResult.InvalidInput, m.TryToggle(7, 1, 1f, 0f, true));
            Assert.IsTrue(m.IsOpen);
            Assert.AreEqual(7u, m.Revision);
        }

        [Test] public void ClockMovingBackwardsDoesNotFreezeTheDoor()
        {
            var m = new DoorModel(false, Gap);
            Press(m, 1000);
            Assert.AreEqual(DoorRequestResult.Accepted, Press(m, 5), "host clock was reset");
            Assert.AreEqual(DoorRequestResult.TooSoon, Press(m, 5.1), "cooldown re-anchored to the new clock");
        }

        [Test] public void RevisionWrapsAndStillMatches()
        {
            var m = new DoorModel(false, 0, startRevision: uint.MaxValue);
            Assert.AreEqual(DoorRequestResult.Accepted, m.TryToggle(uint.MaxValue, 1, 1f, Max, true));
            Assert.AreEqual(0u, m.Revision);
            Assert.AreEqual(DoorRequestResult.Accepted, m.TryToggle(0, 2, 1f, Max, true));
        }

        [Test] public void ConstructorRejectsBadCooldown()
        {
            Assert.Throws<ArgumentOutOfRangeException>(() => new DoorModel(false, -1));
            Assert.Throws<ArgumentOutOfRangeException>(() => new DoorModel(false, double.NaN));
        }

        [Test] public void FourPlayerFuzzKeepsStateConsistent()
        {
            // Four requesters with stale views, random distances, obstruction and jittery clocks.
            var rng = new Random(20261217);
            var m = new DoorModel(false, Gap);
            var seen = new uint[4];
            int accepted = 0;
            double now = 0;
            for (int i = 0; i < 200000; i++)
            {
                now += rng.NextDouble() * 0.2;
                int who = rng.Next(4);
                if (rng.Next(3) == 0) seen[who] = m.Revision;            // a replication update reached this player
                float distance = (float)(rng.NextDouble() * 6.0);
                bool clear = rng.Next(8) != 0;
                uint before = m.Revision;
                bool openBefore = m.IsOpen;
                var r = m.TryToggle(seen[who], now, distance, Max, clear);
                if (r == DoorRequestResult.Accepted)
                {
                    accepted++;
                    Assert.AreEqual(before, seen[who], "accepted only against the current revision");
                    Assert.AreEqual(unchecked(before + 1u), m.Revision);
                    Assert.AreNotEqual(openBefore, m.IsOpen);
                    Assert.LessOrEqual(distance, Max);
                    Assert.IsTrue(clear);
                }
                else
                {
                    Assert.AreEqual(before, m.Revision, r.ToString());
                    Assert.AreEqual(openBefore, m.IsOpen, r.ToString());
                }
            }
            Assert.AreEqual((uint)accepted, m.Revision);
            Assert.AreEqual(accepted % 2 == 1, m.IsOpen);
            Assert.Greater(accepted, 100, "the fuzz should actually toggle the door");
        }
    }
}
