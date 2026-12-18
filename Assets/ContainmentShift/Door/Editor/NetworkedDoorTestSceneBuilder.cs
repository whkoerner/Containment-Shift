#if UNITY_EDITOR
using System.IO;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace ContainmentShift.Door
{
    /// <summary>
    /// Builds Annex_DoorTest.unity, a separate scene for P01-M03-T06, from the existing NetworkPlayer prefab,
    /// the same NetworkManager setup as CoopPrototypeSceneBuilder, one divider wall and one NetworkedDoor.
    /// Never overwrites an existing scene and never edits the shared Annex_Greybox scene, the player
    /// prefab or ProjectSettings (build settings change only through the separate, explicit menu item).
    /// Batch entry point: -executeMethod ContainmentShift.Door.NetworkedDoorTestSceneBuilder.Create
    /// </summary>
    public static class NetworkedDoorTestSceneBuilder
    {
        public const string ScenePath = "Assets/ContainmentShift/Scenes/Annex_DoorTest.unity";
        private const string PlayerPrefabPath = "Assets/ContainmentShift/Prefabs/NetworkPlayer.prefab";

        [MenuItem("Tools/Containment Shift/Door Test/Create Networked Door Test Scene")]
        public static void Create()
        {
            if (EditorApplication.isPlaying)
            {
                Debug.LogWarning("Exit Play mode before building the door test scene.");
                return;
            }
            if (File.Exists(ScenePath))
            {
                Debug.Log("Door test scene already exists; preserving it: " + ScenePath);
                return;
            }

            GameObject playerPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(PlayerPrefabPath);
            if (playerPrefab == null)
            {
                Debug.LogError("Missing " + PlayerPrefabPath + ". Door test scene not created.");
                return;
            }
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath));
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // Same arena footprint as Annex_Greybox, plus a divider wall at z = 6 with a 2 m opening at x = -1..1.
            Block("Floor", new Vector3(0f, -0.5f, 0f), new Vector3(30f, 1f, 30f));
            Block("North Wall", new Vector3(0f, 2f, 15f), new Vector3(30f, 4f, 1f));
            Block("South Wall", new Vector3(0f, 2f, -15f), new Vector3(30f, 4f, 1f));
            Block("East Wall", new Vector3(15f, 2f, 0f), new Vector3(1f, 4f, 30f));
            Block("West Wall", new Vector3(-15f, 2f, 0f), new Vector3(1f, 4f, 30f));
            Block("Divider Left", new Vector3(-8f, 2f, 6f), new Vector3(14f, 4f, 0.5f));
            Block("Divider Right", new Vector3(8f, 2f, 6f), new Vector3(14f, 4f, 0.5f));
            Block("Divider Lintel", new Vector3(0f, 3.3f, 6f), new Vector3(2f, 1.4f, 0.5f));
            Block("Far Room Marker", new Vector3(0f, 0.5f, 11f), new Vector3(1f, 1f, 1f));
            // Within interaction range of the door but between it and the scripted obstruction test position (-4.2, 0, 7).
            // A first CI run showed the old position (3, 0, 4.5) was simply out of range, so the obstruction check never ran.
            Block("Obstruction Pillar", new Vector3(-2.6f, 1.5f, 7f), new Vector3(1f, 3f, 1f));

            GameObject door = new GameObject("Networked Door");
            door.transform.position = new Vector3(-1f, 0f, 6f); // hinge on the left edge of the opening
            NetworkedDoor networkedDoor = door.AddComponent<NetworkedDoor>(); // also adds the NetworkObject
            GameObject panel = GameObject.CreatePrimitive(PrimitiveType.Cube);
            panel.name = "Door Panel";
            panel.transform.SetParent(door.transform, false);
            panel.transform.localPosition = new Vector3(1f, 1.3f, 0f);
            panel.transform.localScale = new Vector3(2f, 2.6f, 0.15f);

            var doorSerialized = new SerializedObject(networkedDoor);
            doorSerialized.FindProperty("hinge").objectReferenceValue = door.transform;
            doorSerialized.FindProperty("interactionPoint").objectReferenceValue = panel.transform;
            doorSerialized.ApplyModifiedPropertiesWithoutUndo();

            GameObject userObject = new GameObject("Door Interaction (local only)");
            NetworkedDoorUser user = userObject.AddComponent<NetworkedDoorUser>();
            var userSerialized = new SerializedObject(user);
            userSerialized.FindProperty("hudDoor").objectReferenceValue = networkedDoor;
            userSerialized.ApplyModifiedPropertiesWithoutUndo();

            GameObject lamp = new GameObject("Test Light");
            lamp.transform.rotation = Quaternion.Euler(50f, -35f, 0f);
            Light light = lamp.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 0.7f;

            GameObject waiting = new GameObject("Waiting Camera");
            waiting.transform.position = new Vector3(0f, 18f, -19f);
            waiting.transform.rotation = Quaternion.Euler(45f, 0f, 0f);
            Camera waitingCamera = waiting.AddComponent<Camera>();
            AudioListener waitingListener = waiting.AddComponent<AudioListener>();

            // Identical to CoopPrototypeSceneBuilder so the session behaves like the shared Annex scene.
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

            // NGO assigns an in-scene NetworkObject's GlobalObjectIdHash in OnValidate, which needs a saved scene.
            // Reopening runs OnValidate; then save again so the hash is stored in the file.
            scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            NetworkObject doorObject = UnityEngine.Object.FindFirstObjectByType<NetworkedDoor>().GetComponent<NetworkObject>();
            EditorUtility.SetDirty(doorObject);
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();

            uint hash = new SerializedObject(doorObject).FindProperty("GlobalObjectIdHash").uintValue;
            if (hash == 0u)
                Debug.LogError("Door NetworkObject has no GlobalObjectIdHash. Open " + ScenePath +
                               ", select 'Networked Door', change and undo any value, and save the scene.");
            else
                Debug.Log("Door test scene ready: " + ScenePath + " (door GlobalObjectIdHash " + hash + "). Click Start Solo / Host, then press E at the door.");
        }

        [MenuItem("Tools/Containment Shift/Door Test/Add Door Test Scene To Build Settings")]
        public static void AddToBuildSettings()
        {
            if (!File.Exists(ScenePath))
            {
                Debug.LogError("Create the door test scene first.");
                return;
            }
            foreach (EditorBuildSettingsScene entry in EditorBuildSettings.scenes)
                if (entry.path == ScenePath) return;

            var updated = new EditorBuildSettingsScene[EditorBuildSettings.scenes.Length + 1];
            for (int i = 0; i < EditorBuildSettings.scenes.Length; i++) updated[i] = EditorBuildSettings.scenes[i];
            updated[updated.Length - 1] = new EditorBuildSettingsScene(ScenePath, true);
            EditorBuildSettings.scenes = updated;
            Debug.Log("Added to Build Settings. This edits ProjectSettings/EditorBuildSettings.asset (shared); do not commit that change.");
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
