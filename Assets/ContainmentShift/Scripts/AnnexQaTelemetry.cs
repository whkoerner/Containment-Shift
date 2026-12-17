using System;
using System.IO;
using System.Linq;
using Unity.Netcode;
using UnityEngine;

// Opt-in telemetry only. The playtest drives the normal game window with OS input.
public sealed class AnnexQaTelemetry : MonoBehaviour
{
    [Serializable]
    private struct Player
    {
        public string id;
        public Vector3 position;
    }

    [Serializable]
    private struct Sample
    {
        public float time;
        public bool listening;
        public bool host;
        public bool focused;
        public bool captured;
        public string owner;
        public Vector3 cameraAngles;
        public Player[] players;
    }

    private string destination;
    private float nextSample;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void Install()
    {
        string[] args = Environment.GetCommandLineArgs();
        int index = Array.IndexOf(args, "-annexTelemetry");
        if (index < 0 || index + 1 >= args.Length) return;
        var target = new GameObject("Annex QA telemetry");
        target.AddComponent<AnnexQaTelemetry>().destination = args[index + 1];
    }

    private void Update()
    {
        if (Time.unscaledTime < nextSample) return;
        nextSample = Time.unscaledTime + 0.05f;

        NetworkManager manager = NetworkManager.Singleton;
        if (manager == null) return;
        NetworkObject local = manager.LocalClient?.PlayerObject;
        CoopPlayerMotor motor = local != null ? local.GetComponent<CoopPlayerMotor>() : null;
        Camera camera = local != null ? local.GetComponentInChildren<Camera>() : null;
        var sample = new Sample
        {
            time = Time.unscaledTime,
            listening = manager.IsListening,
            host = manager.IsHost,
            focused = Application.isFocused,
            captured = motor != null && motor.ControlsCaptured,
            owner = local != null && local.IsSpawned ? local.OwnerClientId.ToString() : "",
            cameraAngles = camera != null ? camera.transform.eulerAngles : Vector3.zero,
            players = manager.SpawnManager == null ? Array.Empty<Player>() :
                manager.SpawnManager.SpawnedObjects.Values.Where(player => player.IsPlayerObject)
                    .Select(player => new Player { id = player.OwnerClientId.ToString(),
                        position = player.transform.position }).ToArray()
        };
        using var file = new StreamWriter(destination, append: true);
        file.WriteLine(JsonUtility.ToJson(sample));
    }
}
