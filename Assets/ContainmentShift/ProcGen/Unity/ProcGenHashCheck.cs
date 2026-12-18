using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace ContainmentShift.ProcGen.Unity
{
    /// <summary>
    /// Player-side determinism check: "-pgHashCheck path/to/hashes-dotnet-1000.txt" regenerates every facility in the
    /// file (written by plain .NET 8) and compares manifest hashes, then quits with 0 (all equal) or 1. Used to prove the
    /// IL2CPP backend produces the same facilities as .NET and Mono. Logs one "[ProcGenHash] SUMMARY" line.
    /// </summary>
    public static class ProcGenHashCheck
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Boot()
        {
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, "-pgHashCheck");
            if (i < 0 || i + 1 >= args.Length) return;
            // Run and quit from a component a few frames in: quitting from inside this callback crashed the IL2CPP release
            // player with SIGSEGV after it had logged its summary (CI run 50220828290).
            var go = new GameObject("ProcGenHashCheck");
            UnityEngine.Object.DontDestroyOnLoad(go);
            go.AddComponent<Runner>().File = args[i + 1];
        }

        private sealed class Runner : MonoBehaviour
        {
            public string File;

            private System.Collections.IEnumerator Start()
            {
                yield return null;
                int code = Run(File);
                yield return null;
                yield return null;
                Debug.Log("[ProcGenHash] QUIT code=" + code);
                Application.Quit(code);
            }
        }

        public static string Backend =>
#if ENABLE_IL2CPP
            "IL2CPP";
#else
            "Mono";
#endif

        public static int Run(string file)
        {
            if (!File.Exists(file)) { Debug.LogError("[ProcGenHash] SUMMARY backend=" + Backend + " error=missing " + file); return 1; }
            ContentCatalog cat = DefaultCatalog.Create();
            var perArchetype = new Dictionary<string, int>();
            int checkedLines = 0, mismatches = 0, seedMismatches = 0;
            string first = "";
            var sw = Stopwatch.StartNew();
            foreach (string line in File.ReadAllLines(file))
            {
                string[] p = line.Split(' ');
                if (p.Length < 5) continue;
                int n = perArchetype.TryGetValue(p[0], out int k) ? k : 0;
                perArchetype[p[0]] = n + 1;
                ulong seed = SeedTree.Facility(SeedTree.Region(1, n % 1000 - 500, n / 1000), (ulong)n); // same derivation as the .NET writer
                if (Seeds.Hex(seed) != p[1]) seedMismatches++;
                GenerationResult res = FacilityGenerator.Generate(cat, p[0], seed);
                string got = res.Success ? Seeds.Hex(Manifest.Hash(res.Layout)) : "FAILED";
                if (got != p[2]) { mismatches++; if (first.Length == 0) first = p[0] + " " + p[1] + " expected " + p[2] + " got " + got; }
                checkedLines++;
            }
            Debug.Log($"[ProcGenHash] SUMMARY backend={Backend} unity={Application.unityVersion} generator={FacilityGenerator.Version} catalog={Seeds.Hex(cat.Hash())} " +
                      $"checked={checkedLines} mismatches={mismatches} seedMismatches={seedMismatches} ms={sw.ElapsedMilliseconds} first={first}");
            return checkedLines == 3000 && mismatches == 0 && seedMismatches == 0 ? 0 : 1;
        }
    }
}
