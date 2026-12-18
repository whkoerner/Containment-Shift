#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace ContainmentShift.Door
{
    /// <summary>
    /// Batch entry point that builds the door test scene as a Windows development player with the
    /// CS_DOOR_AUTOMATION symbol, so the scripted DoorTestAutomation exists only in validation players.
    /// -executeMethod ContainmentShift.Door.DoorValidationBuild.Build [-csScene path] [-csTarget windows|linux] -csOut path\ContainmentShift.exe
    /// Linux players are used by .github/workflows/door-validation.yml (headless, GitHub-hosted runner).
    /// </summary>
    public static class DoorValidationBuild
    {
        private static string Arg(string key, string fallback = "")
        {
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, key);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
        }

        public static void Build()
        {
            string scene = Arg("-csScene", NetworkedDoorTestSceneBuilder.ScenePath);
            string output = Arg("-csOut");
            if (string.IsNullOrEmpty(output)) throw new Exception("Missing -csOut <path to exe>");
            if (!File.Exists(scene)) NetworkedDoorTestSceneBuilder.Create();
            if (!File.Exists(scene)) throw new Exception("Door test scene is missing: " + scene);

            output = Path.GetFullPath(output);
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            BuildReport report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { scene },
                locationPathName = output,
                target = Arg("-csTarget", "windows") == "linux" ? BuildTarget.StandaloneLinux64 : BuildTarget.StandaloneWindows64,
                options = BuildOptions.Development,
                extraScriptingDefines = new[] { "CS_DOOR_AUTOMATION" },
            });
            Debug.Log("DOOR_VALIDATION_BUILD unity=" + Application.unityVersion + " result=" + report.summary.result + " errors=" + report.summary.totalErrors + " path=" + output);
            if (report.summary.result != BuildResult.Succeeded || !File.Exists(output))
                throw new Exception("Door validation build failed: " + report.summary.result);
        }
    }
}
#endif
