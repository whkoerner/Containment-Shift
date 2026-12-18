#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace ContainmentShift.Grab
{
    /// <summary>
    /// Builds Annex_GrabTest.unity as a development player with CS_GRAB_AUTOMATION, so GrabTestAutomation exists
    /// only in validation players. -executeMethod ContainmentShift.Grab.GrabValidationBuild.Build -csTarget linux|windows -csOut path
    /// Used by .github/workflows/grab-validation.yml (Linux, GitHub-hosted runner).
    /// </summary>
    public static class GrabValidationBuild
    {
        private static string Arg(string key, string fallback = "")
        {
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, key);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
        }

        public static void Build()
        {
            string scene = GrabTestSceneBuilder.ScenePath;
            string output = Arg("-csOut");
            if (string.IsNullOrEmpty(output)) throw new Exception("Missing -csOut <path>");
            if (!File.Exists(scene)) GrabTestSceneBuilder.Create();
            if (!File.Exists(scene)) throw new Exception("Grab test scene is missing: " + scene);
            output = Path.GetFullPath(output);
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            BuildReport report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { scene },
                locationPathName = output,
                target = Arg("-csTarget", "windows") == "linux" ? BuildTarget.StandaloneLinux64 : BuildTarget.StandaloneWindows64,
                options = BuildOptions.Development,
                extraScriptingDefines = new[] { "CS_GRAB_AUTOMATION" },
            });
            Debug.Log("GRAB_VALIDATION_BUILD unity=" + Application.unityVersion + " result=" + report.summary.result + " errors=" + report.summary.totalErrors + " path=" + output);
            if (report.summary.result != BuildResult.Succeeded || !File.Exists(output))
                throw new Exception("Grab validation build failed: " + report.summary.result);
        }
    }
}
#endif
