using System;
using System.Globalization;
using System.IO;
using System.Text;
using ContainmentShift.ProcGen.Unity;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace ContainmentShift.ProcGen.EditorTools
{
    /// <summary>
    /// Editor entry points for the procedural generation foundation. Nothing here touches shared Annex assets.
    ///   Tools > Containment Shift > ProcGen > Create demo scene   (Assets/ContainmentShift/Scenes/ProcGen_Demo.unity, never overwrites)
    ///   Tools > Containment Shift > ProcGen > Write seed hashes   (cross-runtime determinism file, see docs/procgen/README.md)
    /// Batch: -executeMethod ContainmentShift.ProcGen.EditorTools.ProcGenEditorTools.WriteHashesBatch -csCount 1000 -csMaster 1 -csOut path
    /// </summary>
    public static class ProcGenEditorTools
    {
        public const string ScenePath = "Assets/ContainmentShift/Scenes/ProcGen_Demo.unity";

        [MenuItem("Tools/Containment Shift/ProcGen/Create demo scene")]
        public static void CreateDemoScene()
        {
            if (File.Exists(ScenePath))
            {
                Debug.LogWarning("[ProcGen] " + ScenePath + " already exists; not overwriting. Delete it first to rebuild.");
                return;
            }
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var light = new GameObject("Directional Light");
            Light l = light.AddComponent<Light>();
            l.type = LightType.Directional;
            l.intensity = 1.1f;
            light.transform.rotation = Quaternion.Euler(55f, -30f, 0f);

            var cam = new GameObject("Overview Camera");
            Camera c = cam.AddComponent<Camera>();
            c.clearFlags = CameraClearFlags.SolidColor;
            c.backgroundColor = new Color(0.08f, 0.09f, 0.1f);
            c.farClipPlane = 500f;
            cam.tag = "MainCamera";
            cam.transform.position = new Vector3(0f, 85f, -55f);
            cam.transform.rotation = Quaternion.Euler(58f, 0f, 0f);

            var demo = new GameObject("ProcGen Demo");
            demo.AddComponent<ProcGenDemo>();

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ProcGen] Created " + ScenePath + ". Enter Play Mode; use the panel to step seeds.");
        }

        [MenuItem("Tools/Containment Shift/ProcGen/Write seed hashes (1000 per archetype)")]
        public static void WriteHashesMenu()
        {
            string path = Path.Combine(Path.GetTempPath(), "ContainmentShift_ProcGen_hashes_unity.txt");
            WriteHashes(1000, 1UL, path);
            EditorUtility.RevealInFinder(path);
        }

        public static void WriteHashesBatch()
        {
            string[] args = Environment.GetCommandLineArgs();
            int count = int.Parse(Arg(args, "-csCount", "1000"), CultureInfo.InvariantCulture);
            ulong master = Seeds.ParseMasterSeed(Arg(args, "-csMaster", "1"));
            string output = Arg(args, "-csOut", Path.Combine(Path.GetTempPath(), "ContainmentShift_ProcGen_hashes_unity.txt"));
            int failures = WriteHashes(count, master, output);
            EditorApplication.Exit(failures == 0 ? 0 : 1);
        }

        /// <summary>
        /// One line per seed: "archetype seed manifestHash rooms attempts". The .NET sweep writes the same file
        /// (tools/procgen: dotnet run -c Release -- N master report hashes), so the two can be diffed byte for byte.
        /// </summary>
        public static int WriteHashes(int count, ulong master, string path)
        {
            ContentCatalog cat = DefaultCatalog.Create();
            var sb = new StringBuilder();
            int failures = 0;
            var watch = System.Diagnostics.Stopwatch.StartNew();
            foreach (FacilityArchetype fac in cat.Facilities)
                for (int i = 0; i < count; i++)
                {
                    ulong seed = SeedTree.Facility(SeedTree.Region(master, i % 1000 - 500, i / 1000), (ulong)i);
                    GenerationResult res = FacilityGenerator.Generate(cat, fac.Id, seed);
                    if (!res.Success) { failures++; sb.Append(fac.Id).Append(' ').Append(Seeds.Hex(seed)).Append(" FAILED\n"); continue; }
                    sb.Append(fac.Id).Append(' ').Append(Seeds.Hex(seed)).Append(' ').Append(Seeds.Hex(Manifest.Hash(res.Layout))).Append(' ')
                      .Append(res.Layout.Rooms.Count).Append(' ').Append(res.AttemptsUsed).Append('\n');
                }
            File.WriteAllText(path, sb.ToString());
            Debug.Log($"[ProcGen] wrote {path}: {count} seeds x {cat.Facilities.Count} archetypes, {failures} failures, {watch.ElapsedMilliseconds} ms, Unity {Application.unityVersion}");
            return failures;
        }

        /// <summary>
        /// Batch: builds the demo scene into a development player (creates the scene first if it is missing).
        /// -executeMethod ContainmentShift.ProcGen.EditorTools.ProcGenEditorTools.BuildDemoPlayer [-csTarget linux|windows] -csOut path
        /// The player accepts -pgMaster, -pgArchetype, -pgFacility, -pgShots N and -pgShotDir dir (see ProcGenDemo).
        /// </summary>
        public static void BuildDemoPlayer()
        {
            string[] args = Environment.GetCommandLineArgs();
            string output = Arg(args, "-csOut", "");
            if (string.IsNullOrEmpty(output)) throw new Exception("Missing -csOut");
            if (!File.Exists(ScenePath)) CreateDemoScene();
            output = Path.GetFullPath(output);
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            var report = UnityEditor.BuildPipeline.BuildPlayer(new UnityEditor.BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = output,
                target = Arg(args, "-csTarget", "linux") == "windows" ? UnityEditor.BuildTarget.StandaloneWindows64 : UnityEditor.BuildTarget.StandaloneLinux64,
                options = UnityEditor.BuildOptions.Development,
            });
            Debug.Log("PROCGEN_DEMO_BUILD unity=" + Application.unityVersion + " result=" + report.summary.result + " path=" + output);
            if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded) throw new Exception("ProcGen demo build failed: " + report.summary.result);
        }

        /// <summary>
        /// Release (non-development) Linux or Windows player using the IL2CPP backend, for the cross-backend hash check.
        /// Switches the scripting backend only for this batch run; do not commit the resulting ProjectSettings change.
        /// -executeMethod ContainmentShift.ProcGen.EditorTools.ProcGenEditorTools.BuildIl2CppHashPlayer -csOut path
        /// </summary>
        public static void BuildIl2CppHashPlayer()
        {
            string[] args = Environment.GetCommandLineArgs();
            string output = Arg(args, "-csOut", "");
            if (string.IsNullOrEmpty(output)) throw new Exception("Missing -csOut");
            if (!File.Exists(ScenePath)) CreateDemoScene();
            var named = UnityEditor.Build.NamedBuildTarget.Standalone;
            PlayerSettings.SetScriptingBackend(named, ScriptingImplementation.IL2CPP);
            output = Path.GetFullPath(output);
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            var report = UnityEditor.BuildPipeline.BuildPlayer(new UnityEditor.BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = output,
                target = Arg(args, "-csTarget", "linux") == "windows" ? UnityEditor.BuildTarget.StandaloneWindows64 : UnityEditor.BuildTarget.StandaloneLinux64,
                options = UnityEditor.BuildOptions.None,
            });
            Debug.Log("PROCGEN_IL2CPP_BUILD unity=" + Application.unityVersion + " backend=" + PlayerSettings.GetScriptingBackend(named) + " result=" + report.summary.result + " path=" + output);
            if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded) throw new Exception("IL2CPP build failed: " + report.summary.result);
        }

        private static string Arg(string[] args, string key, string fallback)
        {
            int i = Array.IndexOf(args, key);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
        }
    }
}
