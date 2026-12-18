#if CS_PGSYNC_AUTOMATION
// Compiled only into validation players built by ProcGenSyncBuild.Build (defines CS_PGSYNC_AUTOMATION).
using System;
using System.Collections;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;

namespace ContainmentShift.ProcGen.Net
{
    /// <summary>
    /// Starts a host or client from the command line (-pgsRole host|client -pgsPort 7777 -pgsExpect N), waits for the
    /// procedural join to finish and logs "[PGSyncTest] RESULT ..." lines. The host stays up until every client it
    /// expected has reported and left (or a timeout), so late joiners can be started at any time by the runner.
    /// </summary>
    public sealed class ProcGenSyncAutomation : MonoBehaviour
    {
        private string role;
        private ushort port;
        private int expect;
        private bool failed;

        private static string Arg(string key, string fallback = "")
        {
            string[] a = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(a, key);
            return i >= 0 && i + 1 < a.Length ? a[i + 1] : fallback;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Boot()
        {
            if (string.IsNullOrEmpty(Arg("-pgsRole"))) return;
            DontDestroyOnLoad(new GameObject("ProcGenSyncAutomation", typeof(ProcGenSyncAutomation)));
        }

        private IEnumerator Start()
        {
            Application.runInBackground = true;
            role = Arg("-pgsRole");
            port = ushort.TryParse(Arg("-pgsPort", "7777"), out ushort p) ? p : (ushort)7777;
            expect = int.TryParse(Arg("-pgsExpect", "2"), out int e) ? e : 2;
            NetworkManager nm = NetworkManager.Singleton;
            var transport = nm.GetComponent<UnityTransport>();
            bool ok;
            if (role == "host") { transport.SetConnectionData("127.0.0.1", port, "0.0.0.0"); ok = nm.StartHost(); }
            else { transport.SetConnectionData("127.0.0.1", port); ok = nm.StartClient(); }
            Result("session_started", ok, role);
            ProcGenSessionSync sync = null;
            float end = Time.realtimeSinceStartup + 60f;
            while ((sync == null || !sync.IsSpawned) && Time.realtimeSinceStartup < end) { sync = FindFirstObjectByType<ProcGenSessionSync>(); yield return null; }
            if (sync == null || !sync.IsSpawned) { Result("spawn", false, "no spawned ProcGenSessionSync"); Quit(); yield break; }

            if (role == "host")
            {
                Result("host_generated", sync.State == ClientSyncState.Ready, "geometry=" + Seeds.Hex(sync.HostGeometryDigest));
                Debug.Log("[PGSyncTest] host READY_FOR_CLIENTS");
                end = Time.realtimeSinceStartup + 300f;
                while (sync.ClientReports.Count < expect - 1 && Time.realtimeSinceStartup < end) yield return null;
                Result("host_all_reports", sync.ClientReports.Count >= expect - 1, "reports=" + sync.ClientReports.Count + " expected=" + (expect - 1));
                end = Time.realtimeSinceStartup + 60f;
                while (nm.ConnectedClients.Count > 1 && Time.realtimeSinceStartup < end) yield return null;
            }
            else
            {
                end = Time.realtimeSinceStartup + 90f;
                while (sync.State != ClientSyncState.Ready && sync.State != ClientSyncState.Failed && Time.realtimeSinceStartup < end) yield return null;
                Debug.Log($"[PGSyncTest] OUTCOME client={nm.LocalClientId} state={sync.State} verdict={sync.LastVerdict} via={sync.Via} geometry={Seeds.Hex(sync.GeometryDigest)}");
                yield return new WaitForSecondsRealtime(1.5f); // let the report RPC leave before disconnecting
            }
            Quit();
        }

        private void Result(string name, bool pass, string detail)
        {
            if (!pass) failed = true;
            Debug.Log($"[PGSyncTest] RESULT role={role} name={name} pass={pass} detail={detail}");
        }

        private void Quit()
        {
            Debug.Log($"[PGSyncTest] FINISHED role={role} failed={failed}");
            if (NetworkManager.Singleton != null && NetworkManager.Singleton.IsListening) NetworkManager.Singleton.Shutdown();
            Application.Quit(failed ? 1 : 0);
        }
    }
}
#endif
