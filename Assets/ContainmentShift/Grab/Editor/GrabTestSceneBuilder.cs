#if UNITY_EDITOR
using System.IO;
using Unity.Netcode;
using Unity.Netcode.Components;
using Unity.Netcode.Transports.UTP;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace ContainmentShift.Grab
{
    /// <summary>
    /// Builds Annex_GrabTest.unity for P01-M03-T07..T09: props of different masses, an obstruction pillar, a narrow
    /// passage, a drop target bin and a crate on an eye-height pedestal (for the input-path test). Uses the shared
    /// NetworkPlayer prefab and the same NetworkManager setup as the door test scene. Never overwrites an existing
    /// scene and never edits the shared Annex scene, the player prefab or ProjectSettings.
    /// Batch entry point: -executeMethod ContainmentShift.Grab.GrabTestSceneBuilder.Create
    /// </summary>
    public static class GrabTestSceneBuilder
    {
        public const string ScenePath = "Assets/ContainmentShift/Scenes/Annex_GrabTest.unity";
        private const string PlayerPrefabPath = "Assets/ContainmentShift/Prefabs/NetworkPlayer.prefab";

        private static Vector3 CrateA => GrabTestLayout.CrateA;
        private static Vector3 CrateB => GrabTestLayout.CrateB;
        private static Vector3 ToolboxC => GrabTestLayout.ToolboxC;
        private static Vector3 PipeD => GrabTestLayout.PipeD;
        private static Vector3 GeneratorE => GrabTestLayout.GeneratorE;
        private static Vector3 PedestalCrateF => GrabTestLayout.PedestalCrateF;

        [MenuItem("Tools/Containment Shift/Grab Test/Create Grab Test Scene")]
        public static void Create()
        {
            if (EditorApplication.isPlaying) { Debug.LogWarning("Exit Play mode before building the grab test scene."); return; }
            if (File.Exists(ScenePath)) { Debug.Log("Grab test scene already exists; preserving it: " + ScenePath); return; }
            GameObject playerPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(PlayerPrefabPath);
            if (playerPrefab == null) { Debug.LogError("Missing " + PlayerPrefabPath + ". Grab test scene not created."); return; }
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath));
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            Block("Floor", new Vector3(0f, -0.5f, 0f), new Vector3(30f, 1f, 30f));
            Block("North Wall", new Vector3(0f, 2f, 15f), new Vector3(30f, 4f, 1f));
            Block("South Wall", new Vector3(0f, 2f, -15f), new Vector3(30f, 4f, 1f));
            Block("East Wall", new Vector3(15f, 2f, 0f), new Vector3(1f, 4f, 30f));
            Block("West Wall", new Vector3(-15f, 2f, 0f), new Vector3(1f, 4f, 30f));

            // Narrow passage: a wall at z = 8 with a 1.2 m gap centred on x = 0.
            Block("Passage Wall Left", new Vector3(-7.8f, 1.5f, 8f), new Vector3(14.4f, 3f, 0.4f));
            Block("Passage Wall Right", new Vector3(7.8f, 1.5f, 8f), new Vector3(14.4f, 3f, 0.4f));

            // Obstruction pillar between the scripted obstruction spot (-2, 0, 0.6) and Toolbox C.
            Block("Obstruction Pillar", new Vector3(-2f, 1.5f, 1.8f), new Vector3(0.8f, 3f, 0.4f));
            Block("Low Obstacle", new Vector3(-6f, 0.3f, 6f), new Vector3(2f, 0.6f, 0.6f));
            Block("Pedestal", new Vector3(PedestalCrateF.x, 0.6f, PedestalCrateF.z), new Vector3(0.6f, 1.2f, 0.6f));

            // Drop target: a low open bin beyond the passage with a trigger that reports what lands in it.
            Vector3 bin = GrabTestLayout.BinCentre;
            Block("Bin North", bin + new Vector3(0f, 0.3f, 1f), new Vector3(2.2f, 0.6f, 0.1f));
            Block("Bin South", bin + new Vector3(0f, 0.3f, -1f), new Vector3(2.2f, 0.6f, 0.1f));
            Block("Bin East", bin + new Vector3(1.05f, 0.3f, 0f), new Vector3(0.1f, 0.6f, 2f));
            Block("Bin West", bin + new Vector3(-1.05f, 0.3f, 0f), new Vector3(0.1f, 0.6f, 2f));
            GameObject target = new GameObject("Drop Target");
            target.transform.position = bin + new Vector3(0f, 0.5f, 0f);
            BoxCollider trigger = target.AddComponent<BoxCollider>();
            trigger.isTrigger = true;
            trigger.size = new Vector3(2f, 1f, 1.9f);
            target.AddComponent<GrabDropTarget>();

            Prop("Crate A", PrimitiveType.Cube, CrateA, new Vector3(0.5f, 0.5f, 0.5f), 2f, "light crate");
            Prop("Crate B", PrimitiveType.Cube, CrateB, new Vector3(0.6f, 0.6f, 0.6f), 4f, "shared crate");
            Prop("Toolbox C", PrimitiveType.Cube, ToolboxC, new Vector3(0.6f, 0.35f, 0.35f), 8f, "toolbox");
            Prop("Pipe D", PrimitiveType.Cube, PipeD, new Vector3(1.2f, 0.2f, 0.2f), 12f, "pipe section");
            Prop("Generator E", PrimitiveType.Cube, GeneratorE, new Vector3(1f, 1f, 1f), 40f, "generator");
            Prop("Crate F", PrimitiveType.Cube, PedestalCrateF, new Vector3(0.5f, 0.5f, 0.5f), 2f, "pedestal crate");

            new GameObject("Grab Interaction (local only)").AddComponent<NetworkedGrabUser>();

            GameObject lamp = new GameObject("Test Light");
            lamp.transform.rotation = Quaternion.Euler(50f, -35f, 0f);
            Light light = lamp.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 0.8f;

            GameObject waiting = new GameObject("Waiting Camera");
            waiting.transform.position = new Vector3(0f, 18f, -16f);
            waiting.transform.rotation = Quaternion.Euler(50f, 0f, 0f);
            Camera waitingCamera = waiting.AddComponent<Camera>();
            AudioListener waitingListener = waiting.AddComponent<AudioListener>();

            GameObject managerObject = new GameObject("NetworkManager");
            UnityTransport transport = managerObject.AddComponent<UnityTransport>();
            NetworkManager manager = managerObject.AddComponent<NetworkManager>();
            manager.NetworkConfig.NetworkTransport = transport;
            manager.NetworkConfig.PlayerPrefab = playerPrefab;
            manager.NetworkConfig.EnableSceneManagement = true;
            CoopNetworkDebugUI ui = managerObject.AddComponent<CoopNetworkDebugUI>();
            var uiSerialized = new SerializedObject(ui);
            uiSerialized.FindProperty("waitingCamera").objectReferenceValue = waitingCamera;
            uiSerialized.FindProperty("waitingAudioListener").objectReferenceValue = waitingListener;
            uiSerialized.ApplyModifiedPropertiesWithoutUndo();

            EditorSceneManager.SaveScene(scene, ScenePath);

            // In-scene NetworkObjects get their GlobalObjectIdHash in OnValidate, which needs a saved scene: reopen and save again.
            scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            foreach (NetworkObject no in Object.FindObjectsByType<NetworkObject>(FindObjectsSortMode.None)) EditorUtility.SetDirty(no);
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();

            int missing = 0;
            foreach (NetworkObject no in Object.FindObjectsByType<NetworkObject>(FindObjectsSortMode.None))
                if (new SerializedObject(no).FindProperty("GlobalObjectIdHash").uintValue == 0u) { missing++; Debug.LogError("No GlobalObjectIdHash on " + no.name); }
            Debug.Log("Grab test scene ready: " + ScenePath + (missing == 0 ? "" : " (" + missing + " objects missing a GlobalObjectIdHash)") +
                      ". Start Solo / Host, aim at a prop, E to grab or drop, F or left mouse to throw.");
        }

        private static void Prop(string name, PrimitiveType shape, Vector3 position, Vector3 size, float mass, string label)
        {
            GameObject go = GameObject.CreatePrimitive(shape);
            go.name = name;
            go.transform.position = position;
            go.transform.localScale = size;
            go.AddComponent<NetworkObject>();
            Rigidbody body = go.AddComponent<Rigidbody>();
            body.mass = mass;
            body.interpolation = RigidbodyInterpolation.Interpolate;
            body.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            body.maxAngularVelocity = 20f;
            NetworkTransform nt = go.AddComponent<NetworkTransform>(); // default: server authority, interpolated on clients
            nt.Interpolate = true;
            go.AddComponent<NetworkRigidbody>();                        // clients keep the body kinematic
            NetworkedGrabbable g = go.AddComponent<NetworkedGrabbable>();
            var so = new SerializedObject(g);
            so.FindProperty("displayName").stringValue = label;
            so.ApplyModifiedPropertiesWithoutUndo();
        }

        private static void Block(string name, Vector3 position, Vector3 scale)
        {
            GameObject block = GameObject.CreatePrimitive(PrimitiveType.Cube);
            block.name = name;
            block.transform.position = position;
            block.transform.localScale = scale;
        }
    }
}
#endif
