#if CS_GRAB_AUTOMATION
// Compiled only into validation players built by GrabValidationBuild (it defines CS_GRAB_AUTOMATION).
// Activated by -csGrabRole host|client on the command line; never present in a normal Editor or release build.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using Unity.Collections;
using Unity.Netcode;
using Unity.Netcode.Components;
using Unity.Netcode.Transports.UTP;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;

namespace ContainmentShift.Grab
{
    /// <summary>
    /// Scripted multi-process grab checks (P01-M03-T07..T09). Processes coordinate through NGO named messages
    /// ("go:phase" from the host, "done:phase" back), never wall-clock guesses. Every verdict is one log line:
    /// "[GrabTest] RESULT role=.. scenario=.. name=.. pass=True|False detail=..". Settled positions are logged as
    /// "[GrabTest] SETTLE role=.. client=.. phase=.. obj=.. pos=x,y,z" so the runner can compare peers.
    /// Scenarios: host basic|cycles|latejoin|disconnect|inputhost; client basic|observer|cycles|latejoin|dropper|rejoin|input.
    /// Except for "input", requests are API calls (RequestGrab etc.), not the aim/E-key path.
    /// </summary>
    public sealed class GrabTestAutomation : MonoBehaviour
    {
        private const string Channel = "cs-grabtest";
        private string role, scenario;
        private ushort port;
        private int expect;
        private float timeoutScale = 1f;
        private bool failed, lastWaitOk;
        private NetworkManager nm;
        private NetworkedGrabUser grabUser;
        private readonly List<string> inbox = new List<string>();
        private readonly List<ulong> rttSamples = new List<ulong>();

        private static string Arg(string key, string fallback = "")
        {
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, key);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Boot()
        {
            if (string.IsNullOrEmpty(Arg("-csGrabRole"))) return;
            DontDestroyOnLoad(new GameObject("GrabTestAutomation", typeof(GrabTestAutomation)));
        }

        private void Start()
        {
            role = Arg("-csGrabRole");
            scenario = Arg("-csGrabScenario", "basic");
            port = ushort.TryParse(Arg("-csGrabPort", "7777"), out ushort p) ? p : (ushort)7777;
            expect = int.TryParse(Arg("-csGrabExpect", "2"), out int e) ? e : 2;
            timeoutScale = float.TryParse(Arg("-csGrabTimeoutScale", "1"), NumberStyles.Float, CultureInfo.InvariantCulture, out float ts) && ts >= 1f ? ts : 1f;
            StartCoroutine(Main());
            StartCoroutine(SampleRtt());
        }

        private IEnumerator Main()
        {
            Application.runInBackground = true;
            nm = NetworkManager.Singleton;
            if (nm == null) { Result("setup", false, "no NetworkManager"); Quit(); yield break; }
            grabUser = FindFirstObjectByType<NetworkedGrabUser>();
            if (grabUser != null) grabUser.AcceptInput = scenario == "input"; // aim streaming continues either way

            StartSession();
            yield return WaitFor(() => nm.IsConnectedClient || nm.IsServer, 60f, "connect");
            yield return WaitFor(() => nm.LocalClient != null && nm.LocalClient.PlayerObject != null && Find("Crate A") != null && Find("Crate A").IsSpawned, 60f, "spawn");
            if (!lastWaitOk) { Result("spawn", false, "timeout"); Quit(); yield break; }
            nm.CustomMessagingManager.RegisterNamedMessageHandler(Channel, OnMessage);
            Say("started", "client=" + nm.LocalClientId);

            IEnumerator body = (role, scenario) switch
            {
                ("host", "cycles") => HostCycles(),
                ("host", "latejoin") => HostLateJoin(),
                ("host", "disconnect") => HostDisconnect(),
                ("host", "inputhost") => HostInput(),
                ("host", _) => HostBasic(),
                (_, "observer") => ClientBasic(false),
                (_, "cycles") => ClientCycles(),
                (_, "latejoin") => ClientLateJoin(),
                (_, "dropper") => ClientDropper(),
                (_, "rejoin") => ClientRejoin(),
                (_, "input") => ClientInput(),
                _ => ClientBasic(true),
            };
            yield return StartCoroutine(body);
            Quit();
        }

        // =====================================================================  basic (2 or 4 players)

        private IEnumerator HostBasic()
        {
            Teleport(new Vector3(-1f, 0f, -2f), 0f);
            yield return WaitFor(() => nm.ConnectedClients.Count >= expect, 120f, "players");
            Result("players_connected", lastWaitOk && nm.ConnectedClients.Count == expect, "count=" + nm.ConnectedClients.Count + " expected=" + expect);
            if (!lastWaitOk) yield break;
            // Client ids follow connection order, not process start order: the lead client announces its id.
            yield return WaitMsg(m => m.StartsWith("lead:"), 60f);
            ulong c1 = ulong.Parse(Take(m => m.StartsWith("lead:")).Substring(5));
            NetworkedGrabbable a = Find("Crate A");
            yield return new WaitForSeconds(1f);

            yield return Phase("grab", c1);
            Result("host_sees_client_holder", a.Holder == c1 && a.Revision == 1, Describe(a));
            yield return new WaitForSeconds(1.5f);
            float err = Vector3.Distance(a.transform.position, HoldPoint(c1));
            Result("held_object_reaches_hold_point", err < 0.4f, "error=" + err.ToString("F2") + " m");

            yield return Phase("carry", c1);
            yield return new WaitForSeconds(1f);
            err = Vector3.Distance(a.transform.position, HoldPoint(c1));
            Result("carried_object_follows_holder", a.Holder == c1 && err < 0.5f, "error=" + err.ToString("F2") + " m " + Describe(a));

            // Unauthorized manipulation and contested grab while held: the host is not the holder.
            int before = a.RejectionCount;
            uint rev = a.Revision;
            a.RequestRelease();
            a.RequestThrow();
            a.RequestGrab();
            yield return new WaitForSeconds(0.5f);
            Result("non_holder_release_throw_rejected", a.Holder == c1 && a.Revision == rev && a.RejectionCount >= before + 2, Describe(a) + " rejections+" + (a.RejectionCount - before));
            Result("grab_while_held_rejected", a.LastRejection == GrabResult.AlreadyHeld && a.Holder == c1, "last=" + a.LastRejection);

            yield return Phase("dupes", c1);
            yield return Phase("release", c1);
            Result("host_sees_release", a.Holder == GrabLease.NoHolder && a.LastReleaseReason == ReleaseReason.Released, Describe(a));
            yield return Settle(a, "drop");
            Result("dropped_object_rests_on_floor", Mathf.Abs(a.transform.position.y - 0.25f) < 0.06f && a.Body.linearVelocity.magnitude < 0.05f,
                Describe(a) + " speed=" + a.Body.linearVelocity.magnitude.ToString("F3") + " sleeping=" + a.Body.IsSleeping());

            yield return Phase("throwgrab", c1);
            Vector3 releasePoint = a.transform.position;
            yield return Phase("throw", c1);
            Result("host_sees_throw", a.Holder == GrabLease.NoHolder && a.LastReleaseReason == ReleaseReason.Thrown, Describe(a));
            yield return Settle(a, "throw");
            float travel = Horizontal(a.transform.position - releasePoint);
            Result("thrown_object_travels_and_rests", travel > 2f && a.Body.linearVelocity.magnitude < 0.05f, "travel=" + travel.ToString("F2") + " m " + Describe(a));

            yield return Phase("rejects", c1);
            yield return ContestRounds(a: Find("Crate B"), rounds: 10);
            yield return Phase("passage", c1);
            NetworkedGrabbable crate = a;
            yield return new WaitForSeconds(0.2f);
            yield return Phase("bindrop", c1);
            yield return Settle(crate, "bin");
            bool inBin = GrabDropTarget.Instance != null && GrabDropTarget.Instance.Contains(crate);
            Result("dropped_into_target", inBin, Describe(crate));

            yield return FinalSnapshot("final");
            Broadcast("go:quit");
            yield return WaitFor(() => nm.ConnectedClients.Count <= 1, 120f, "clients leave");
            yield return RestartCheck();
        }

        private IEnumerator ClientBasic(bool lead)
        {
            NetworkedGrabbable a = Find("Crate A");
            Teleport(new Vector3(lead ? 0f : 3f + nm.LocalClientId, 0f, lead ? 1.5f : -3f), 0f);
            if (lead) Send("lead:" + nm.LocalClientId);
            while (true)
            {
                yield return WaitMsg(m => m.StartsWith("go:"), 600f);
                if (!lastWaitOk) { Result("host_messages", false, "no message"); yield break; }
                string phase = Take(m => m.StartsWith("go:")).Substring(3);
                if (phase == "quit") yield break;
                if (phase.StartsWith("contest")) { yield return ContestTurn(Find("Crate B"), phase); continue; }
                if (phase == "final") { yield return FinalSnapshot("final"); SendDone(phase); continue; }
                if (!lead) { SendDone(phase); continue; }

                switch (phase)
                {
                    case "grab":
                        a.RequestGrab();
                        yield return WaitFor(() => a.Holder == nm.LocalClientId, 10f, "grab");
                        Result("client_grab_accepted", lastWaitOk && a.Revision == 1, Describe(a));
                        yield return new WaitForSeconds(1.5f);
                        float viewErr = Vector3.Distance(a.transform.position, LocalHoldPoint());
                        Result("client_view_near_hold_point", viewErr < 0.8f, "error=" + viewErr.ToString("F2") + " m (includes interpolation delay)");
                        break;
                    case "carry":
                        yield return Walk(new Vector3(0f, 0f, 1.5f), new Vector3(3f, 0f, 1.5f), 0f);
                        yield return new WaitForSeconds(1f);
                        viewErr = Vector3.Distance(a.transform.position, LocalHoldPoint());
                        Result("client_view_follows_carry", viewErr < 0.8f, "error=" + viewErr.ToString("F2") + " m");
                        break;
                    case "dupes":
                        int r0 = a.RejectionCount;
                        a.RequestGrab();                                         // duplicate grab by the holder
                        yield return WaitFor(() => a.RejectionCount > r0, 5f, "dup");
                        Result("duplicate_grab_rejected", lastWaitOk && a.LastRejection == GrabResult.AlreadyHolder, "last=" + a.LastRejection);
                        int r1 = a.RejectionCount;
                        a.RequestWithRevision(false, a.Revision - 1);           // stale release
                        yield return WaitFor(() => a.RejectionCount > r1, 5f, "stale");
                        Result("stale_release_rejected", lastWaitOk && a.LastRejection == GrabResult.StaleRevision && a.Holder == nm.LocalClientId, "last=" + a.LastRejection + " " + Describe(a));
                        break;
                    case "release":
                        a.RequestRelease();
                        yield return WaitFor(() => a.Holder == GrabLease.NoHolder, 10f, "release");
                        Result("client_release_accepted", lastWaitOk, Describe(a));
                        yield return Settle(a, "drop");
                        break;
                    case "throwgrab":
                        Teleport(a.transform.position + new Vector3(0f, -a.transform.position.y, -1.3f), 0f);
                        yield return new WaitForSeconds(0.8f);
                        a.RequestGrab();
                        yield return WaitFor(() => a.Holder == nm.LocalClientId, 10f, "regrab");
                        Result("regrab_after_drop", lastWaitOk, Describe(a));
                        yield return new WaitForSeconds(1f);
                        break;
                    case "throw":
                        a.RequestThrow();
                        yield return WaitFor(() => a.Holder == GrabLease.NoHolder, 10f, "throw");
                        Result("client_throw_accepted", lastWaitOk && a.LastReleaseReason == ReleaseReason.Thrown, Describe(a));
                        yield return Settle(a, "throw");
                        break;
                    case "rejects":
                        yield return Rejects();
                        break;
                    case "passage":
                        // Carry Crate A from wherever it landed through the 1.2 m passage, then hold it above the bin.
                        Vector3 start = new Vector3(a.transform.position.x, 0f, a.transform.position.z - 1.3f);
                        Teleport(start, 0f);
                        yield return new WaitForSeconds(0.8f);
                        a.RequestGrab();
                        yield return WaitFor(() => a.Holder == nm.LocalClientId, 10f, "passage grab");
                        Result("passage_grab", lastWaitOk, Describe(a));
                        yield return Walk(start, new Vector3(0f, 0f, 4.5f), 0f);
                        yield return new WaitForSeconds(1f);
                        yield return Walk(new Vector3(0f, 0f, 4.5f), new Vector3(0f, 0f, 9.4f), 0f);
                        yield return new WaitForSeconds(1.5f);
                        Result("carried_through_passage", a.Holder == nm.LocalClientId && a.transform.position.z > 9.5f, Describe(a));
                        break;
                    case "bindrop":
                        a.RequestRelease();
                        yield return WaitFor(() => a.Holder == GrabLease.NoHolder, 10f, "bin release");
                        yield return Settle(a, "bin");
                        Result("client_sees_object_in_target", GrabDropTarget.Instance != null && GrabDropTarget.Instance.Contains(a), Describe(a));
                        break;
                }
                SendDone(phase);
            }
        }

        private IEnumerator Rejects()
        {
            NetworkedGrabbable e = Find("Generator E"), b = Find("Crate B"), c = Find("Toolbox C");
            Teleport(GrabTestLayout.GeneratorE + new Vector3(0f, -GrabTestLayout.GeneratorE.y, -1.6f), 0f);
            yield return new WaitForSeconds(0.8f);
            yield return ExpectReject(e, GrabResult.TooHeavy, "too_heavy_rejected");
            Teleport(new Vector3(0f, 0f, -10f), 0f);
            yield return new WaitForSeconds(0.8f);
            yield return ExpectReject(b, GrabResult.OutOfRange, "out_of_range_rejected");
            Teleport(new Vector3(-2f, 0f, 0.6f), 0f); // Obstruction Pillar between the eye and Toolbox C, which is in range
            yield return new WaitForSeconds(0.8f);
            yield return ExpectReject(c, GrabResult.Obstructed, "obstructed_rejected");
        }

        private IEnumerator ExpectReject(NetworkedGrabbable g, GrabResult expected, string check)
        {
            int r0 = g.RejectionCount;
            uint rev = g.Revision;
            g.RequestGrab();
            yield return WaitFor(() => g.RejectionCount > r0, 5f, check);
            Result(check, lastWaitOk && g.LastRejection == expected && g.Revision == rev && g.Holder == GrabLease.NoHolder, "last=" + g.LastRejection + " " + Describe(g));
        }

        // Contest: every player requests the same crate as soon as the host says go. Exactly one may win.
        private IEnumerator ContestRounds(NetworkedGrabbable a, int rounds)
        {
            int hostWins = 0, clientWins = 0, bad = 0;
            ulong me = nm.LocalClientId;
            Teleport(GrabTestLayout.CrateB + new Vector3(-1f, -GrabTestLayout.CrateB.y, -1.3f), 0f);
            yield return Phase("contest-setup", 0);
            for (int i = 0; i < rounds; i++)
            {
                yield return WaitFor(() => a.Holder == GrabLease.NoHolder, 10f, "free");
                yield return new WaitForSeconds(0.3f);
                string phase = "contest" + i;
                Broadcast("go:" + phase);
                int r0 = a.RejectionCount;
                yield return new WaitForSecondsRealtime(EstimatedOneWaySeconds());
                a.RequestGrab();
                yield return WaitAllDone(phase, 15f);
                yield return new WaitForSeconds(0.3f);
                ulong holder = a.Holder;
                bool oneHolder = holder != GrabLease.NoHolder;
                bool hostWon = holder == me;
                bool hostRejectedIfLost = hostWon || a.RejectionCount > r0;
                int clientWinners = 0, clientRejected = 0;
                foreach (string reply in TakeAll(m => m.StartsWith("contest:" + i + ":")))
                {
                    if (reply.EndsWith(":won")) clientWinners++;
                    if (reply.EndsWith(":rejected")) clientRejected++;
                }
                int winners = clientWinners + (hostWon ? 1 : 0);
                int contenders = nm.ConnectedClients.Count;
                bool ok = oneHolder && winners == 1 && hostRejectedIfLost && clientRejected == contenders - 1 - (hostWon ? 0 : 1);
                if (!ok) bad++;
                if (hostWon) hostWins++; else clientWins++;
                Say("contest", $"round={i} holder={NetworkedGrabbable.HolderText(holder)} winners={winners} clientRejected={clientRejected} contenders={contenders} ok={ok}");
                if (hostWon) a.RequestRelease();
                else SendTo(holder, "go:contest-release" + i);
                yield return WaitFor(() => a.Holder == GrabLease.NoHolder, 10f, "contest release");
            }
            Result("contested_grab_exactly_one_holder", bad == 0, $"rounds={rounds} bad={bad} hostWins={hostWins} clientWins={clientWins} contenders={nm.ConnectedClients.Count}");
        }

        private IEnumerator ContestTurn(NetworkedGrabbable b, string phase)
        {
            if (phase == "contest-setup")
            {
                Teleport(GrabTestLayout.CrateB + new Vector3(0.4f * (nm.LocalClientId % 4), -GrabTestLayout.CrateB.y, -1.4f), 0f);
                yield return new WaitForSeconds(1f);
                SendDone(phase);
                yield break;
            }
            if (phase.StartsWith("contest-release"))
            {
                b.RequestRelease();
                yield break;
            }
            string round = phase.Substring("contest".Length);
            int r0 = b.RejectionCount;
            b.RequestGrab();
            yield return WaitFor(() => b.Holder != GrabLease.NoHolder && (b.Holder == nm.LocalClientId || b.RejectionCount > r0), 10f, "contest outcome");
            string outcome = b.Holder == nm.LocalClientId ? "won" : b.RejectionCount > r0 ? "rejected" : "unknown";
            Send("contest:" + round + ":" + outcome);
            SendDone(phase);
        }

        // =====================================================================  100 grab/release/throw cycles

        private IEnumerator HostCycles()
        {
            Teleport(new Vector3(-3f, 0f, -3f), 0f);
            yield return WaitFor(() => nm.ConnectedClients.Count >= 2, 120f, "players");
            NetworkedGrabbable a = Find("Crate A");
            ulong c1 = FirstRemote();
            int wrongHolder = 0, transitions = 0;
            uint lastRev = a.Revision;
            bool clientDone = false;
            Broadcast("go:cycles");
            while (!clientDone)
            {
                if (a.Revision != lastRev)
                {
                    transitions += (int)(a.Revision - lastRev);
                    lastRev = a.Revision;
                    if (a.Holder != GrabLease.NoHolder && a.Holder != c1) wrongHolder++;
                }
                clientDone = TakeAll(m => m.StartsWith("done:cycles")).Count > 0;
                if (nm.ConnectedClients.Count < 2) break;
                yield return null;
            }
            int count = 0;
            foreach (NetworkedGrabbable g in NetworkedGrabbable.All) count++;
            Result("cycles_host_revision", a.Revision == 200 && transitions == 200, "rev=" + a.Revision + " transitions=" + transitions);
            Result("cycles_no_foreign_holder", wrongHolder == 0, "wrongHolder=" + wrongHolder);
            Result("cycles_no_duplicate_instances", count == 6, "grabbables=" + count);
            yield return Settle(a, "cycles");
            Broadcast("go:quit");
            yield return WaitFor(() => nm.ConnectedClients.Count <= 1, 60f, "client leaves");
        }

        private IEnumerator ClientCycles()
        {
            NetworkedGrabbable a = Find("Crate A");
            yield return WaitMsg(m => m == "go:cycles", 120f);
            Take(m => m == "go:cycles");
            int grabs = 0, releases = 0, throws = 0, failures = 0, rejections0 = a.RejectionCount;
            float worstGrabMs = 0f;
            for (int i = 0; i < 100; i++)
            {
                // Stand 1.3 m behind wherever the crate is, facing +z.
                Vector3 p = a.transform.position;
                Teleport(new Vector3(p.x, 0f, p.z - 1.3f), 0f);
                yield return new WaitForSeconds(0.35f);
                float t0 = Time.realtimeSinceStartup;
                a.RequestGrab();
                yield return WaitFor(() => a.Holder == nm.LocalClientId, 5f, "cycle grab " + i);
                if (!lastWaitOk) { failures++; Say("cycle-fail", "grab i=" + i + " last=" + a.LastRejection + " " + Describe(a)); continue; }
                worstGrabMs = Mathf.Max(worstGrabMs, (Time.realtimeSinceStartup - t0) * 1000f);
                grabs++;
                yield return new WaitForSeconds(0.25f);
                bool throwIt = i % 10 == 9;
                if (throwIt) a.RequestThrow(); else a.RequestRelease();
                yield return WaitFor(() => a.Holder == GrabLease.NoHolder, 5f, "cycle end " + i);
                if (!lastWaitOk) { failures++; Say("cycle-fail", "end i=" + i + " " + Describe(a)); continue; }
                if (throwIt) { throws++; yield return Settle(a, "cycle" + i, log: false); }
                else releases++;
                if (Mathf.Abs(a.transform.position.x) > 12f || Mathf.Abs(a.transform.position.z - 0f) > 12f)
                {
                    Say("cycle-note", "crate far from centre " + Describe(a));
                }
            }
            Result("cycles_completed", grabs == 100 && releases + throws == 100 && failures == 0,
                $"grabs={grabs} releases={releases} throws={throws} failures={failures} rejections={a.RejectionCount - rejections0} worstGrabAckMs={worstGrabMs:F0}");
            SendDone("cycles");
            yield return WaitMsg(m => m == "go:quit", 120f);
        }

        // =====================================================================  late join

        private IEnumerator HostLateJoin()
        {
            NetworkedGrabbable a = Find("Crate A");
            Teleport(new Vector3(0f, 0f, 1.5f), 0f);
            yield return new WaitForSeconds(1f);
            a.RequestGrab();
            yield return WaitFor(() => a.Holder == nm.LocalClientId, 10f, "host grab");
            Result("host_holds_before_join", lastWaitOk, Describe(a));
            yield return new WaitForSeconds(1.5f);
            Say("READY_FOR_LATE_CLIENT", Describe(a));
            yield return WaitFor(() => nm.ConnectedClients.Count >= 2, 120f, "late client");
            yield return WaitMsg(m => m == "done:latejoin-seen", 60f);
            Take(m => m == "done:latejoin-seen");
            a.RequestRelease();
            yield return WaitFor(() => a.Holder == GrabLease.NoHolder, 10f, "release");
            yield return Settle(a, "latejoin");
            Broadcast("go:latejoin-released");
            yield return WaitFor(() => nm.ConnectedClients.Count <= 1, 120f, "late client leaves");
        }

        private IEnumerator ClientLateJoin()
        {
            NetworkedGrabbable a = Find("Crate A");
            ulong holder = a.Holder; uint rev = a.Revision;
            yield return new WaitForSeconds(0.5f);
            Vector3 expectedHold = new Vector3(0f, 1.6f, 1.5f + GrabMotionSettings.Default.HoldDistance);
            float err = Vector3.Distance(a.transform.position, expectedHold);
            Result("latejoin_holder_state", holder == NetworkManager.ServerClientId && rev == 1, "at spawn holder=" + NetworkedGrabbable.HolderText(holder) + " rev=" + rev);
            Result("latejoin_held_pose", err < 0.5f, "error from host hold point=" + err.ToString("F2") + " m");
            Send("done:latejoin-seen");
            yield return WaitMsg(m => m == "go:latejoin-released", 60f);
            Result("latejoin_sees_release", a.Holder == GrabLease.NoHolder, Describe(a));
            yield return Settle(a, "latejoin");
        }

        // =====================================================================  disconnect while holding, then rejoin

        private IEnumerator HostDisconnect()
        {
            NetworkedGrabbable c = Find("Toolbox C");
            Teleport(new Vector3(-6f, 0f, -3f), 0f);
            yield return WaitFor(() => c.Holder != GrabLease.NoHolder && c.Holder != nm.LocalClientId, 180f, "dropper grabs");
            ulong dropper = c.Holder;
            Result("dropper_holds", lastWaitOk, Describe(c));
            float t0 = Time.realtimeSinceStartup;
            yield return WaitFor(() => c.Holder == GrabLease.NoHolder, 90f, "release after disconnect");
            float seconds = Time.realtimeSinceStartup - t0;
            Result("disconnect_releases_object", lastWaitOk && c.LastReleaseReason == ReleaseReason.Disconnected && !nm.ConnectedClients.ContainsKey(dropper),
                Describe(c) + " after " + seconds.ToString("F1") + " s");
            yield return Settle(c, "disconnect");
            Result("released_object_falls_and_rests", c.transform.position.y < 0.35f && c.Body.linearVelocity.magnitude < 0.05f && !c.Body.isKinematic,
                Describe(c) + " useGravity=" + c.Body.useGravity);
            Say("READY_FOR_REJOIN", Describe(c));
            yield return WaitFor(() => nm.ConnectedClients.Count >= 2, 120f, "rejoin");
            yield return new WaitForSeconds(2f);
            Result("rejoin_one_avatar_per_client", CountPlayers() == nm.ConnectedClients.Count, "playerObjects=" + CountPlayers() + " clients=" + nm.ConnectedClients.Count);
            yield return WaitMsg(m => m == "done:rejoin", 60f);
            Result("rejoin_can_grab_released_object", c.Holder != GrabLease.NoHolder && c.Holder != dropper, Describe(c));
            Broadcast("go:quit");
            yield return WaitFor(() => nm.ConnectedClients.Count <= 1, 60f, "rejoiner leaves");
        }

        private IEnumerator ClientDropper()
        {
            NetworkedGrabbable c = Find("Toolbox C");
            Teleport(GrabTestLayout.ToolboxC + new Vector3(0f, -GrabTestLayout.ToolboxC.y, 1.4f), 180f);
            yield return new WaitForSeconds(1f);
            c.RequestGrab();
            yield return WaitFor(() => c.Holder == nm.LocalClientId, 10f, "dropper grab");
            Result("dropper_grabbed", lastWaitOk, Describe(c));
            yield return new WaitForSeconds(1f);
            Say("HOLDING_READY_TO_DIE", Describe(c)); // the runner kills this process with SIGKILL (no clean disconnect)
            yield return new WaitForSeconds(600f);
        }

        private IEnumerator ClientRejoin()
        {
            NetworkedGrabbable c = Find("Toolbox C");
            Result("rejoin_sees_free_object", c.Holder == GrabLease.NoHolder && c.LastReleaseReason == ReleaseReason.Disconnected, Describe(c));
            Result("rejoin_one_avatar_per_client_local", CountPlayers() == 2, "playerObjects=" + CountPlayers());
            Vector3 p = c.transform.position;
            Teleport(new Vector3(p.x, 0f, p.z + 1.4f), 180f); // the Obstruction Pillar is on the -z side of the toolbox
            yield return new WaitForSeconds(1f);
            c.RequestGrab();
            yield return WaitFor(() => c.Holder == nm.LocalClientId, 10f, "rejoin grab");
            if (!lastWaitOk) Say("rejoin-grab", "last=" + c.LastRejection);
            Result("rejoin_grab", lastWaitOk, Describe(c));
            Send("done:rejoin");
            yield return WaitMsg(m => m == "go:quit", 60f);
        }

        // =====================================================================  real input path (aim + E / F keys)

        private IEnumerator HostInput()
        {
            Teleport(new Vector3(-4f, 0f, -3f), 0f);
            yield return WaitFor(() => nm.ConnectedClients.Count >= 2, 120f, "players");
            NetworkedGrabbable f = Find("Crate F");
            yield return WaitFor(() => f.Holder != GrabLease.NoHolder, 120f, "input grab");
            Result("host_sees_input_grab", lastWaitOk, Describe(f));
            yield return WaitMsg(m => m == "done:input", 120f);
            Result("host_final_input_state", f.Holder == GrabLease.NoHolder && f.Revision >= 4, Describe(f));
            Broadcast("go:quit");
            yield return WaitFor(() => nm.ConnectedClients.Count <= 1, 60f, "client leaves");
        }

        private IEnumerator ClientInput()
        {
            NetworkedGrabbable f = Find("Crate F");
            var kb = InputSystem.AddDevice<Keyboard>("CSAutomationKeyboard");
            Teleport(new Vector3(GrabTestLayout.PedestalCrateF.x, 0f, GrabTestLayout.PedestalCrateF.z - 1.5f), 0f);
            yield return new WaitForSeconds(1f);
            Say("input-env", "cursorLock=" + Cursor.lockState + " batch=" + Application.isBatchMode + " keyboards=" + Keyboard.current?.name);
            yield return WaitFor(() => grabUser != null && grabUser.Aimed == f, 5f, "aim");
            Result("input_aim_targets_prop", lastWaitOk, "aimed=" + (grabUser != null && grabUser.Aimed != null ? grabUser.Aimed.name : "none") + " cursorLock=" + Cursor.lockState);
            if (!lastWaitOk) { Send("done:input"); yield break; }
            yield return Press(kb, Key.E);
            yield return WaitFor(() => f.Holder == nm.LocalClientId, 5f, "E grab");
            Result("input_E_grabs", lastWaitOk, Describe(f));
            yield return new WaitForSeconds(1f);
            yield return Press(kb, Key.E);
            yield return WaitFor(() => f.Holder == GrabLease.NoHolder, 5f, "E drop");
            Result("input_E_drops", lastWaitOk && f.LastReleaseReason == ReleaseReason.Released, Describe(f));
            yield return Settle(f, "input-drop", log: false);
            Vector3 p = f.transform.position;
            Teleport(new Vector3(p.x, 0f, p.z - 1.3f), 0f);
            yield return new WaitForSeconds(1f);
            yield return WaitFor(() => grabUser.Aimed == f, 2f, "re-aim");
            if (lastWaitOk) yield return Press(kb, Key.E); // dropped back onto the pedestal: still at eye level
            else f.RequestGrab();                          // fell off: below eye level, so grab through the API
            Say("input-regrab", "viaKey=" + lastWaitOk);
            yield return WaitFor(() => f.Holder == nm.LocalClientId, 5f, "regrab");
            yield return new WaitForSeconds(0.8f);
            yield return Press(kb, Key.F);
            yield return WaitFor(() => f.Holder == GrabLease.NoHolder, 5f, "F throw");
            Result("input_F_throws", lastWaitOk && f.LastReleaseReason == ReleaseReason.Thrown, Describe(f));
            Send("done:input");
            yield return WaitMsg(m => m == "go:quit", 60f);
        }

        private static IEnumerator Press(Keyboard kb, Key key)
        {
            InputSystem.QueueStateEvent(kb, new KeyboardState(key));
            yield return null;
            yield return null;
            InputSystem.QueueStateEvent(kb, new KeyboardState());
            yield return null;
            yield return null;
        }

        // =====================================================================  shared steps

        private IEnumerator Phase(string phase, ulong waitFor)
        {
            Broadcast("go:" + phase);
            yield return WaitAllDone(phase, 120f);
            if (!lastWaitOk) Result("phase_" + phase, false, "clients did not finish");
        }

        private IEnumerator WaitAllDone(string phase, float seconds)
        {
            int needed = nm.ConnectedClients.Count - 1;
            float end = Time.realtimeSinceStartup + seconds * timeoutScale;
            int got = 0;
            while (got < needed)
            {
                got += TakeAll(m => m == "done:" + phase).Count;
                if (Time.realtimeSinceStartup > end) { lastWaitOk = false; Say("timeout", "done:" + phase + " got=" + got + "/" + needed); yield break; }
                yield return null;
            }
            lastWaitOk = true;
        }

        private IEnumerator FinalSnapshot(string phase)
        {
            if (role == "host") Broadcast("go:" + phase);
            foreach (NetworkedGrabbable g in NetworkedGrabbable.All) yield return Settle(g, phase);
            int count = NetworkedGrabbable.All.Count;
            int held = 0;
            foreach (NetworkedGrabbable g in NetworkedGrabbable.All) if (g.IsHeld) held++;
            Result("no_duplicate_instances", count == 6, "grabbables=" + count);
            Result("final_nothing_held", held == 0, "held=" + held);
            if (role == "host") yield return WaitAllDone(phase, 60f);
        }

        // Waits until the object has moved less than 2 mm over 0.5 s on this peer, then logs its position.
        private IEnumerator Settle(NetworkedGrabbable g, string phase, bool log = true)
        {
            float end = Time.realtimeSinceStartup + 15f * timeoutScale;
            Vector3 last = g.transform.position;
            float still = 0f;
            while (still < 0.5f && Time.realtimeSinceStartup < end)
            {
                yield return new WaitForSeconds(0.1f);
                Vector3 now = g.transform.position;
                still = (now - last).magnitude < 0.002f ? still + 0.1f : 0f;
                last = now;
            }
            if (log)
            {
                Vector3 p = g.transform.position;
                Debug.Log($"[GrabTest] SETTLE role={role} client={nm.LocalClientId} phase={phase} obj={g.name} holder={NetworkedGrabbable.HolderText(g.Holder)} rev={g.Revision} settled={still >= 0.5f} pos={p.x:F3},{p.y:F3},{p.z:F3}");
            }
        }

        private IEnumerator Walk(Vector3 from, Vector3 to, float yaw)
        {
            int steps = Mathf.CeilToInt(Vector3.Distance(from, to) / 0.25f);
            for (int i = 1; i <= steps; i++)
            {
                Teleport(Vector3.Lerp(from, to, (float)i / steps), yaw);
                yield return new WaitForSeconds(0.1f);
            }
        }

        private IEnumerator RestartCheck()
        {
            nm.Shutdown();
            yield return WaitFor(() => !nm.IsListening && !nm.ShutdownInProgress, 20f, "shutdown");
            StartSession();
            yield return WaitFor(() => Find("Crate A") != null && Find("Crate A").IsSpawned, 30f, "respawn");
            yield return new WaitForSeconds(1f);
            int bad = 0;
            string detail = "";
            foreach (NetworkedGrabbable g in NetworkedGrabbable.All)
            {
                if (g.IsHeld || g.Revision != 0) { bad++; detail += " " + g.name + ":" + Describe(g); }
            }
            float drift = Vector3.Distance(Find("Crate A").transform.position, GrabTestLayout.CrateA);
            Result("restart_clears_ownership", bad == 0, "bad=" + bad + detail);
            Result("restart_restores_authored_pose", drift < 0.05f, "Crate A drift=" + drift.ToString("F3") + " m");
        }

        // =====================================================================  helpers

        private Vector3 HoldPoint(ulong client)
        {
            NetworkObject player = nm.ConnectedClients[client].PlayerObject;
            return player.transform.position + Vector3.up * 1.6f + player.transform.forward * GrabMotionSettings.Default.HoldDistance;
        }

        private Vector3 LocalHoldPoint()
        {
            Camera cam = nm.LocalClient.PlayerObject.GetComponentInChildren<Camera>();
            Transform t = nm.LocalClient.PlayerObject.transform;
            Vector3 fwd = cam != null ? cam.transform.forward : t.forward;
            return t.position + Vector3.up * 1.6f + fwd * GrabMotionSettings.Default.HoldDistance;
        }

        private static float Horizontal(Vector3 v) => new Vector2(v.x, v.z).magnitude;

        private ulong FirstRemote()
        {
            ulong best = ulong.MaxValue;
            foreach (ulong id in nm.ConnectedClientsIds) if (id != nm.LocalClientId && id < best) best = id;
            return best; // only for two-process scenarios, where there is exactly one remote client
        }

        private static int CountPlayers()
        {
            int n = 0;
            foreach (NetworkObject no in FindObjectsByType<NetworkObject>(FindObjectsSortMode.None)) if (no.IsPlayerObject && no.IsSpawned) n++;
            return n;
        }

        private float EstimatedOneWaySeconds()
        {
            ulong worst = 0;
            foreach (ulong id in nm.ConnectedClientsIds)
                if (id != nm.LocalClientId) worst = Math.Max(worst, nm.NetworkConfig.NetworkTransport.GetCurrentRtt(id));
            return Mathf.Clamp(worst / 2000f, 0f, 0.5f);
        }

        private static NetworkedGrabbable Find(string name)
        {
            foreach (NetworkedGrabbable g in NetworkedGrabbable.All) if (g.name == name) return g;
            return null;
        }

        private static string Describe(NetworkedGrabbable g)
        {
            Vector3 p = g.transform.position;
            return $"obj={g.name} holder={NetworkedGrabbable.HolderText(g.Holder)} rev={g.Revision} reason={g.LastReleaseReason} pos={p.x:F2},{p.y:F2},{p.z:F2}";
        }

        private void StartSession()
        {
            var transport = nm.GetComponent<UnityTransport>();
            bool ok;
            if (role == "host") { transport.SetConnectionData("127.0.0.1", port, "0.0.0.0"); ok = nm.StartHost(); }
            else { transport.SetConnectionData("127.0.0.1", port); ok = nm.StartClient(); }
            if (!ok) Result("start_session", false, "StartHost/StartClient returned false");
        }

        private void Teleport(Vector3 position, float yaw)
        {
            NetworkObject player = nm.LocalClient.PlayerObject;
            var controller = player.GetComponent<CharacterController>();
            if (controller != null) controller.enabled = false;
            player.GetComponent<NetworkTransform>().Teleport(position, Quaternion.Euler(0f, yaw, 0f), player.transform.localScale);
            if (controller != null) controller.enabled = true;
        }

        // ---- messaging (NGO named messages, reliable sequenced)

        private void OnMessage(ulong sender, FastBufferReader reader)
        {
            reader.ReadValueSafe(out string text);
            inbox.Add(text);
        }

        private void Send(string text)
        {
            if (nm.IsServer) { inbox.Add(text); return; }
            using var w = new FastBufferWriter(256, Allocator.Temp);
            w.WriteValueSafe(text);
            nm.CustomMessagingManager.SendNamedMessage(Channel, NetworkManager.ServerClientId, w);
        }

        private void SendDone(string phase) => Send("done:" + phase);

        private void Broadcast(string text)
        {
            using var w = new FastBufferWriter(256, Allocator.Temp);
            w.WriteValueSafe(text);
            var targets = new List<ulong>();
            foreach (ulong id in nm.ConnectedClientsIds) if (id != nm.LocalClientId) targets.Add(id);
            if (targets.Count > 0) nm.CustomMessagingManager.SendNamedMessage(Channel, targets, w);
        }

        private void SendTo(ulong client, string text)
        {
            using var w = new FastBufferWriter(256, Allocator.Temp);
            w.WriteValueSafe(text);
            nm.CustomMessagingManager.SendNamedMessage(Channel, client, w);
        }

        private string Take(Func<string, bool> match)
        {
            int i = inbox.FindIndex(m => match(m));
            if (i < 0) return null;
            string s = inbox[i];
            inbox.RemoveAt(i);
            return s;
        }

        private List<string> TakeAll(Func<string, bool> match)
        {
            var taken = inbox.FindAll(m => match(m));
            inbox.RemoveAll(m => match(m));
            return taken;
        }

        private IEnumerator WaitMsg(Func<string, bool> match, float seconds)
        {
            yield return WaitFor(() => inbox.Exists(m => match(m)) || (!nm.IsServer && !nm.IsConnectedClient), seconds, "message");
            if (!nm.IsServer && !nm.IsConnectedClient) lastWaitOk = false;
        }

        private IEnumerator WaitFor(Func<bool> condition, float seconds, string what)
        {
            float end = Time.realtimeSinceStartup + seconds * timeoutScale;
            while (!condition())
            {
                if (Time.realtimeSinceStartup > end) { lastWaitOk = false; Say("timeout", what); yield break; }
                yield return null;
            }
            lastWaitOk = true;
        }

        private IEnumerator SampleRtt()
        {
            while (true)
            {
                yield return new WaitForSecondsRealtime(1f);
                if (nm == null || !nm.IsConnectedClient || nm.IsServer) continue;
                ulong rtt = nm.NetworkConfig.NetworkTransport.GetCurrentRtt(NetworkManager.ServerClientId);
                rttSamples.Add(rtt);
            }
        }

        private void Say(string tag, string detail) => Debug.Log($"[GrabTest] {role} {tag} {detail}");

        private void Result(string name, bool pass, string detail)
        {
            if (!pass) failed = true;
            Debug.Log($"[GrabTest] RESULT role={role} scenario={scenario} name={name} pass={pass} detail={detail}");
        }

        private void Quit()
        {
            if (rttSamples.Count > 0)
            {
                var s = new List<ulong>(rttSamples);
                s.Sort();
                Debug.Log($"[GrabTest] NET_SUMMARY role={role} samples={s.Count} median_ms={s[s.Count / 2]} p95_ms={s[Mathf.Min(s.Count - 1, (int)(s.Count * 0.95f))]} max_ms={s[s.Count - 1]}");
            }
            Debug.Log($"[GrabTest] FINISHED role={role} scenario={scenario} failed={failed}");
            if (nm != null && nm.IsListening) nm.Shutdown();
            Application.Quit(failed ? 1 : 0);
        }
    }
}
#endif
