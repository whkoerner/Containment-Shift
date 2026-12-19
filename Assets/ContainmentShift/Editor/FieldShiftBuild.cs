using System;
using System.IO;
using ContainmentShift.ProcGen;
using ContainmentShift.Grab;
using ContainmentShift.Door;
using Unity.Netcode;
using Unity.Netcode.Components;
using Unity.Netcode.Transports.UTP;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEditor.Build.Reporting;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class FieldShiftBuild
{
    const string SceneFile = "Assets/ContainmentShift/Scenes/FieldShift.unity";

    [MenuItem("Tools/Containment Shift/Open first-person shift")]
    public static void Open()
    {
        if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
        if (File.Exists(SceneFile))
        {
            EditorSceneManager.OpenScene(SceneFile);
            return;
        }
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, OpenSceneMode.Single);
        var layout = FieldShift.Generate();
        var net = new GameObject("NetworkManager");
        var transport = net.AddComponent<UnityTransport>();
        var manager = net.AddComponent<NetworkManager>();
        manager.NetworkConfig.NetworkTransport = transport;
        manager.NetworkConfig.EnableSceneManagement = true;
        manager.NetworkConfig.PlayerPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(
            "Assets/ContainmentShift/Prefabs/NetworkPlayer.prefab");
        if (!manager.NetworkConfig.PlayerPrefab) throw new InvalidOperationException("Player prefab missing");
        var wait = new GameObject("Waiting");
        wait.transform.position = new Vector3(0, 2, 2);
        wait.transform.rotation = Quaternion.Euler(15, 180, 0);
        var ui = new SerializedObject(net.AddComponent<CoopNetworkDebugUI>());
        ui.FindProperty("waitingCamera").objectReferenceValue = wait.AddComponent<Camera>();
        ui.FindProperty("waitingAudioListener").objectReferenceValue = wait.AddComponent<AudioListener>();
        ui.ApplyModifiedPropertiesWithoutUndo();

        var shift = new GameObject("Shift");
        shift.AddComponent<NetworkObject>();
        shift.AddComponent<FieldShift>();
        var users = new GameObject("Interaction");
        users.AddComponent<NetworkedDoorUser>();
        users.AddComponent<NetworkedGrabUser>();
        var portal = System.Linq.Enumerable.Single(FacilityDynamicSockets.Doors(layout), d => d.Room == layout.Entry);
        if (portal.AlongZ || portal.Width != 2) throw new InvalidOperationException("Entry socket changed");
        var door = new GameObject("Entry shutter");
        door.transform.position = new Vector3(portal.X - 0.98f, 0, portal.Z);
        door.AddComponent<NetworkObject>();
        var panel = GameObject.CreatePrimitive(PrimitiveType.Cube);
        panel.transform.SetParent(door.transform, false);
        panel.transform.localPosition = new Vector3(.98f, 1.08f, 0);
        panel.transform.localScale = new Vector3(1.96f, 2.14f, .10f);
        var ds = new SerializedObject(door.AddComponent<NetworkedDoor>());
        ds.FindProperty("hinge").objectReferenceValue = door.transform;
        ds.FindProperty("interactionPoint").objectReferenceValue = panel.transform;
        ds.FindProperty("openingDegrees").floatValue = -90f;
        ds.ApplyModifiedPropertiesWithoutUndo();

        foreach (var socket in FacilityDynamicSockets.Props(layout, 3))
        {
            var prop = GameObject.CreatePrimitive(PrimitiveType.Cube);
            prop.name = "Salvage " + socket.Room;
            prop.transform.position = new Vector3(socket.X, .23f, socket.Z);
            prop.transform.localScale = Vector3.one * .42f;
            prop.AddComponent<NetworkObject>();
            var rb = prop.AddComponent<Rigidbody>();
            rb.mass = 3;
            rb.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            prop.AddComponent<NetworkTransform>().Interpolate = true;
            prop.AddComponent<NetworkRigidbody>();
            prop.AddComponent<NetworkedGrabbable>();
        }
        if (!EditorSceneManager.SaveScene(scene, SceneFile)) throw new IOException(SceneFile);
        scene = EditorSceneManager.OpenScene(SceneFile);
        var hashes = new System.Collections.Generic.HashSet<uint>();
        foreach (var obj in UnityEngine.Object.FindObjectsByType<NetworkObject>(FindObjectsSortMode.None))
        {
            EditorUtility.SetDirty(obj);
            uint hash = new SerializedObject(obj).FindProperty("GlobalObjectIdHash").uintValue;
            if (hash == 0 || !hashes.Add(hash)) throw new InvalidOperationException("Invalid network ID " + obj.name);
        }
        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene);
    }

    public static void Linux() => Build(BuildTarget.StandaloneLinux64, "build/Field/Field.x86_64");
    [MenuItem("Tools/Containment Shift/Build first-person Windows player")]
    public static void Windows() => Build(BuildTarget.StandaloneWindows64, "Builds/Windows/ContainmentShift.exe");

    static void Build(BuildTarget target, string path)
    {
        Open();
        if (SceneManager.GetActiveScene().path != SceneFile || !UnityEngine.Object.FindFirstObjectByType<FieldShift>())
            throw new InvalidOperationException("Expected isolated FieldShift scene");
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        var result = BuildPipeline.BuildPlayer(new[] { SceneFile }, path, target, BuildOptions.Development);
        if (result.summary.result != BuildResult.Succeeded) throw new InvalidOperationException("Build failed");
    }
}
