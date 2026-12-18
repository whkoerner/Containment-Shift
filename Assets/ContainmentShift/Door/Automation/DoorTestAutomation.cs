#if CS_DOOR_AUTOMATION
// Compiled only into validation players built by DoorValidationBuild (it defines CS_DOOR_AUTOMATION).
// It never exists in a normal Editor or release build. Activated by -csDoorRole host|client on the command line.
using System;
using System.Collections;
using Unity.Netcode;
using Unity.Netcode.Components;
using Unity.Netcode.Transports.UTP;
using UnityEngine;

namespace ContainmentShift.Door
{
    /// <summary>
    /// Scripted two-process door check. Roles synchronise on replicated door revisions, not on wall-clock
    /// guesses. Every verdict is one log line: "[DoorTest] RESULT role=.. name=.. pass=True|False detail=..".
    /// It calls RequestToggle directly, so the aim, E key and prompt path is NOT covered; check that by hand.
    /// Arguments: -csDoorRole host|client  -csDoorScenario basic|latejoin|observer  -csDoorPort 7777  -csDoorExpect 2
    /// </summary>
    public sealed class DoorTestAutomation : MonoBehaviour
    {
        private string role, scenario;
        private ushort port;
        private int expect;
        private bool failed, lastWaitOk;
        private NetworkedDoor door;
        private float timeoutScale = 1f;
        private readonly System.Collections.Generic.List<ulong> rttSamples = new System.Collections.Generic.List<ulong>();

        private static string Arg(string key, string fallback = "")
        {
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, key);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Boot()
        {
            if (string.IsNullOrEmpty(Arg("-csDoorRole"))) return;
            DontDestroyOnLoad(new GameObject("DoorTestAutomation", typeof(DoorTestAutomation)));
        }

        private void Start()
        {
            role = Arg("-csDoorRole");
            scenario = Arg("-csDoorScenario", "basic");
            port = ushort.TryParse(Arg("-csDoorPort", "7777"), out ushort p) ? p : (ushort)7777;
            expect = int.TryParse(Arg("-csDoorExpect", "2"), out int e) ? e : 2;
            timeoutScale = float.TryParse(Arg("-csDoorTimeoutScale", "1"), System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out float ts) && ts >= 1f ? ts : 1f;
            StartCoroutine(Main());
            StartCoroutine(SampleRtt());
        }

        // Independent in-game check of what the network path really looks like (transport-measured RTT, ms).
        // Compare with the proxy's own counters; a mismatch means the impairment is not what was configured.
        private IEnumerator SampleRtt()
        {
            while (true)
            {
                yield return new WaitForSecondsRealtime(1f);
                NetworkManager nm = NetworkManager.Singleton;
                if (nm == null || !nm.IsConnectedClient || nm.IsServer) continue;
                ulong rtt = nm.NetworkConfig.NetworkTransport.GetCurrentRtt(NetworkManager.ServerClientId);
                rttSamples.Add(rtt);
                Debug.Log($"[DoorTest] NET role={role} rtt_ms={rtt}");
            }
        }

        private void LogRttSummary()
        {
            if (rttSamples.Count == 0) return;
            var sorted = new System.Collections.Generic.List<ulong>(rttSamples);
            sorted.Sort();
            Debug.Log($"[DoorTest] NET_SUMMARY role={role} samples={sorted.Count} median_ms={sorted[sorted.Count / 2]} p95_ms={sorted[Mathf.Min(sorted.Count - 1, (int)(sorted.Count * 0.95f))]} max_ms={sorted[sorted.Count - 1]}");
        }

        private IEnumerator Main()
        {
            Application.runInBackground = true; // two players share one desktop
            NetworkManager nm = NetworkManager.Singleton;
            if (nm == null) { Result("setup", false, "no NetworkManager in scene"); Quit(); yield break; }

            StartSession(nm);
            yield return StartCoroutine(WaitFor(() => FindDoor() && door.IsSpawned && nm.LocalClient != null && nm.LocalClient.PlayerObject != null, 60f, "spawn"));
            if (!lastWaitOk) { Result("spawn", false, "timeout"); Quit(); yield break; }
            Say("started", "listening=" + nm.IsListening);

            if (role == "host") yield return StartCoroutine(scenario == "latejoin" ? HostLateJoin(nm) : HostBasic(nm));
            else if (scenario == "observer") yield return StartCoroutine(Observer());
            else if (scenario == "latejoin") yield return StartCoroutine(ClientLateJoin());
            else yield return StartCoroutine(ClientBasic());
            Quit();
        }

        // ---------------- host ----------------

        private IEnumerator HostBasic(NetworkManager nm)
        {
            Teleport(new Vector3(-0.5f, 0f, 4f));
            yield return StartCoroutine(WaitFor(() => nm.ConnectedClients.Count >= expect, 90f, "players"));
            Result("players_connected", lastWaitOk && nm.ConnectedClients.Count == expect, "count=" + nm.ConnectedClients.Count + " expected=" + expect);
            if (!lastWaitOk) yield break;

            yield return new WaitForSeconds(1f);
            door.RequestToggle();
            yield return StartCoroutine(WaitFor(() => door.Revision == 1 && door.IsOpen, 10f, "host toggle"));
            Result("host_toggle", lastWaitOk, "rev=" + door.Revision + " open=" + door.IsOpen);

            yield return StartCoroutine(WaitFor(() => door.Revision >= 2, 60f, "client toggle"));
            Result("client_toggle_seen_by_host", lastWaitOk && door.Revision == 2 && !door.IsOpen, "rev=" + door.Revision + " open=" + door.IsOpen);

            yield return new WaitForSeconds(0.5f); // cooldown has passed; press as the client does
            door.RequestToggle();
            yield return new WaitForSeconds(3f);
            Result("simultaneous_single_toggle", door.Revision == 3 && door.IsOpen, "rev=" + door.Revision + " open=" + door.IsOpen + " (3 = exactly one of the two presses applied)");

            yield return StartCoroutine(WaitFor(() => nm.ConnectedClients.Count <= 1, 120f, "clients leave"));
            yield return StartCoroutine(RestartCheck(nm));
        }

        private IEnumerator HostLateJoin(NetworkManager nm)
        {
            Teleport(new Vector3(-0.5f, 0f, 4f));
            yield return new WaitForSeconds(1f);
            door.RequestToggle();
            yield return StartCoroutine(WaitFor(() => door.Revision == 1 && door.IsOpen, 10f, "host toggle"));
            Result("host_open_before_join", lastWaitOk, "rev=" + door.Revision);
            Say("READY_FOR_LATE_CLIENT", "rev=" + door.Revision);
            yield return StartCoroutine(WaitFor(() => nm.ConnectedClients.Count >= expect, 120f, "late client"));
            yield return StartCoroutine(WaitFor(() => nm.ConnectedClients.Count <= 1, 120f, "late client leaves"));
        }

        private IEnumerator RestartCheck(NetworkManager nm)
        {
            nm.Shutdown();
            yield return StartCoroutine(WaitFor(() => !nm.IsListening && !nm.ShutdownInProgress, 20f, "shutdown"));
            StartSession(nm);
            yield return StartCoroutine(WaitFor(() => FindDoor() && door.IsSpawned, 30f, "respawn"));
            yield return null; yield return null;
            Result("restart_resets_door", lastWaitOk && door.Revision == 0 && !door.IsOpen, "rev=" + door.Revision + " open=" + door.IsOpen);
        }

        // ---------------- clients ----------------

        private IEnumerator ClientBasic()
        {
            Teleport(new Vector3(0.5f, 0f, 4f));
            yield return StartCoroutine(WaitFor(() => door.Revision >= 1, 90f, "host toggle"));
            yield return StartCoroutine(WaitFor(() => door.PoseErrorDegrees() < 1f, 5f, "pose"));
            Result("sees_host_toggle", lastWaitOk && door.IsOpen && door.Revision == 1, "rev=" + door.Revision + " open=" + door.IsOpen + " poseErr=" + door.PoseErrorDegrees().ToString("F1"));

            yield return new WaitForSeconds(0.6f);
            door.RequestToggle();
            yield return StartCoroutine(WaitFor(() => door.Revision == 2 && !door.IsOpen, 10f, "client toggle"));
            Result("client_toggle", lastWaitOk, "rev=" + door.Revision + " open=" + door.IsOpen);

            yield return new WaitForSeconds(0.5f);
            door.RequestToggle();
            yield return new WaitForSeconds(3f);
            yield return StartCoroutine(WaitFor(() => door.PoseErrorDegrees() < 1f, 5f, "pose"));
            Result("simultaneous_view_agrees", door.Revision == 3 && door.IsOpen && lastWaitOk, "rev=" + door.Revision + " open=" + door.IsOpen);

            Teleport(new Vector3(0f, 0f, -5f)); // about 11 m away
            yield return new WaitForSeconds(0.8f);
            uint before = door.Revision;
            door.RequestToggle();
            yield return new WaitForSeconds(1.5f);
            Result("range_rejected", door.Revision == before, "rev " + before + " -> " + door.Revision);

            Teleport(new Vector3(-4.2f, 0f, 7f)); // about 3.1 m from the door (in range), but the Obstruction Pillar is in the line of sight
            yield return new WaitForSeconds(0.8f);
            before = door.Revision;
            door.RequestToggle();
            yield return new WaitForSeconds(1.5f);
            Result("obstruction_rejected", door.Revision == before, "rev " + before + " -> " + door.Revision);
        }

        private IEnumerator ClientLateJoin()
        {
            bool open = door.IsOpen; uint rev = door.Revision;
            yield return null; yield return null;
            float err = door.PoseErrorDegrees();
            Result("latejoin_state", open && rev == 1, "at spawn: rev=" + rev + " open=" + open);
            Result("latejoin_pose_snapped", err < 1f, "poseErr after 2 frames=" + err.ToString("F1"));
            yield return new WaitForSeconds(1f);
        }

        private IEnumerator Observer()
        {
            Teleport(new Vector3(1.5f, 0f, 3f));
            yield return StartCoroutine(WaitFor(() => door.Revision >= 3, 120f, "final state"));
            yield return StartCoroutine(WaitFor(() => door.PoseErrorDegrees() < 1f, 5f, "pose"));
            Result("observer_sees_final", lastWaitOk && door.IsOpen, "rev=" + door.Revision + " open=" + door.IsOpen);
        }

        // ---------------- helpers ----------------

        private void StartSession(NetworkManager nm)
        {
            var transport = nm.GetComponent<UnityTransport>();
            bool ok;
            if (role == "host") { transport.SetConnectionData("127.0.0.1", port, "0.0.0.0"); ok = nm.StartHost(); }
            else { transport.SetConnectionData("127.0.0.1", port); ok = nm.StartClient(); }
            if (!ok) Result("start_session", false, "StartHost/StartClient returned false");
        }

        private bool FindDoor()
        {
            if (door == null) door = FindFirstObjectByType<NetworkedDoor>();
            return door != null;
        }

        private void Teleport(Vector3 position)
        {
            NetworkObject player = NetworkManager.Singleton.LocalClient.PlayerObject;
            var controller = player.GetComponent<CharacterController>();
            if (controller != null) controller.enabled = false;
            player.GetComponent<NetworkTransform>().Teleport(position, Quaternion.identity, player.transform.localScale);
            if (controller != null) controller.enabled = true;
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

        private void Say(string tag, string detail) => Debug.Log($"[DoorTest] {role} {tag} {detail}");

        private void Result(string name, bool pass, string detail)
        {
            if (!pass) failed = true;
            Debug.Log($"[DoorTest] RESULT role={role} scenario={scenario} name={name} pass={pass} detail={detail}");
        }

        private void Quit()
        {
            LogRttSummary();
            Debug.Log($"[DoorTest] FINISHED role={role} scenario={scenario} failed={failed}");
            if (NetworkManager.Singleton != null && NetworkManager.Singleton.IsListening) NetworkManager.Singleton.Shutdown();
            Application.Quit(failed ? 1 : 0);
        }
    }
}
#endif
