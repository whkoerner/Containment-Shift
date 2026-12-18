#if UNITY_EDITOR
using System;
using System.IO;
using ContainmentShift.ProcGen.Unity;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace ContainmentShift.ProcGen.Net
{
    /// <summary>
    /// Builds ProcGen_SyncTest.unity: a NetworkManager (no player prefab), one in-scene ProcGenSessionSync and one
    /// ProcGenDemo that only builds what the sync component hands it. Separate from the shared Annex scene.
    /// Batch: -executeMethod ContainmentShift.ProcGen.Net.ProcGenSyncSceneBuilder.BuildPlayer -csTarget linux -csOut path
    /// </summary>
    public static class ProcGenSyncSceneBuilder
    {
        public const string ScenePath = "Assets/ContainmentShift/Scenes/ProcGen_SyncTest.unity";

        [MenuItem("Tools/Containment Shift/ProcGen/Create Multiplayer Sync Test Scene")]
        public static void Create()
        {
            if (File.Exists(ScenePath)) { Debug.Log("Sync test scene already exists; preserving it: " + ScenePath); return; }
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath));
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var facilityGo = new GameObject("Facility");
            ProcGenDemo demo = facilityGo.AddComponent<ProcGenDemo>();
            var demoSo = new SerializedObject(demo);
            demoSo.FindProperty("buildOnStart").boolValue = false;
            demoSo.ApplyModifiedPropertiesWithoutUndo();

            var sessionGo = new GameObject("ProcGen Session");
            sessionGo.AddComponent<NetworkObject>();
            ProcGenSessionSync sync = sessionGo.AddComponent<ProcGenSessionSync>();
            var syncSo = new SerializedObject(sync);
            syncSo.FindProperty("facility").objectReferenceValue = demo;
            syncSo.ApplyModifiedPropertiesWithoutUndo();

            var camGo = new GameObject("Main Camera") { tag = "MainCamera" };
            camGo.AddComponent<Camera>();
            camGo.transform.SetPositionAndRotation(new Vector3(0f, 60f, -20f), Quaternion.Euler(70f, 0f, 0f));
            var lamp = new GameObject("Light");
            lamp.transform.rotation = Quaternion.Euler(50f, -35f, 0f);
            lamp.AddComponent<Light>().type = LightType.Directional;

            var managerGo = new GameObject("NetworkManager");
            UnityTransport transport = managerGo.AddComponent<UnityTransport>();
            NetworkManager manager = managerGo.AddComponent<NetworkManager>();
            manager.NetworkConfig.NetworkTransport = transport;
            manager.NetworkConfig.EnableSceneManagement = true;

            EditorSceneManager.SaveScene(scene, ScenePath);
            scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            EditorUtility.SetDirty(UnityEngine.Object.FindFirstObjectByType<ProcGenSessionSync>().GetComponent<NetworkObject>());
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();
            uint hash = new SerializedObject(UnityEngine.Object.FindFirstObjectByType<ProcGenSessionSync>().GetComponent<NetworkObject>()).FindProperty("GlobalObjectIdHash").uintValue;
            Debug.Log("ProcGen sync test scene ready: " + ScenePath + " GlobalObjectIdHash=" + hash);
        }

        private static string Arg(string key, string fallback = "")
        {
            string[] a = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(a, key);
            return i >= 0 && i + 1 < a.Length ? a[i + 1] : fallback;
        }

        /// <summary>Development player of the sync test scene with CS_PGSYNC_AUTOMATION.</summary>
        public static void BuildPlayer()
        {
            if (!File.Exists(ScenePath)) Create();
            string output = Path.GetFullPath(Arg("-csOut", "build/ProcGenSync/ProcGenSync.x86_64"));
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            BuildReport report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = output,
                target = Arg("-csTarget", "linux") == "windows" ? BuildTarget.StandaloneWindows64 : BuildTarget.StandaloneLinux64,
                options = BuildOptions.Development,
                extraScriptingDefines = new[] { "CS_PGSYNC_AUTOMATION" },
            });
            Debug.Log("PGSYNC_BUILD unity=" + Application.unityVersion + " result=" + report.summary.result + " path=" + output);
            if (report.summary.result != BuildResult.Succeeded) throw new Exception("ProcGen sync build failed: " + report.summary.result);
        }
    }
}
#endif
