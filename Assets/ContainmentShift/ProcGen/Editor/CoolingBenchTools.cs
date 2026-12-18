using ContainmentShift.ProcGen.Unity;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace ContainmentShift.ProcGen.EditorTools
{
    public static class CoolingBenchTools
    {
        private const string Path = "Assets/ContainmentShift/Scenes/ProcGen_CoolingBench.unity";

        [MenuItem("Tools/Containment Shift/ProcGen/Open coolant recovery bench")]
        public static void OpenBench()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            if (AssetDatabase.LoadAssetAtPath<SceneAsset>(Path) != null)
                EditorSceneManager.OpenScene(Path);
            else
                CreateBench();
        }

        public static void BuildBench()
        {
            CreateBench();
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { Path },
                locationPathName = "build/CoolingBench/CoolingBench.x86_64",
                target = BuildTarget.StandaloneLinux64,
                options = BuildOptions.Development
            });
            if (report.summary.result != BuildResult.Succeeded)
                throw new BuildFailedException("Cooling bench player failed to build.");
        }

        private static void CreateBench()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
            new GameObject("Coolant Recovery Bench").AddComponent<CoolingBench>();
            if (!EditorSceneManager.SaveScene(scene, Path))
                throw new BuildFailedException("Cooling bench scene failed to save.");
        }
    }
}
