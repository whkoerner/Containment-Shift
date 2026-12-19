using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;

/// <summary>
/// Temporary on-screen Host / Join buttons for testing on one machine.
/// Replace with a real menu and Relay sessions in a later phase.
/// </summary>
[RequireComponent(typeof(NetworkManager))]
[RequireComponent(typeof(UnityTransport))]
public sealed class CoopNetworkDebugUI : MonoBehaviour
{
    [SerializeField] private string address = "127.0.0.1";
    [SerializeField] private int port = 7777;
    [SerializeField] private Camera waitingCamera;
    [SerializeField] private AudioListener waitingAudioListener;

    private NetworkManager networkManager;
    private UnityTransport transport;
    public bool SoloRequested { get; private set; }

    private void Awake()
    {
        networkManager = GetComponent<NetworkManager>();
        transport = GetComponent<UnityTransport>();
    }

    private CoopPlayerMotor LocalMotor()
    {
        var player = networkManager.LocalClient?.PlayerObject;
        return player == null ? null : player.GetComponent<CoopPlayerMotor>();
    }

    private void Update()
    {
        bool waiting = !networkManager.IsClient || LocalMotor() == null;
        if (waitingCamera != null && waitingCamera.enabled != waiting)
            waitingCamera.enabled = waiting;
        if (waitingAudioListener != null && waitingAudioListener.enabled != waiting)
            waitingAudioListener.enabled = waiting;
    }

    internal bool StartHost(bool solo)
    {
        SoloRequested = solo;
        transport.SetConnectionData(address, (ushort)Mathf.Clamp(port, 1, 65535), solo ? "127.0.0.1" : "0.0.0.0");
        bool started = networkManager.StartHost();
        if (!started) Debug.LogError("StartHost failed.");
        return started;
    }

    private void OnGUI()
    {
        if (networkManager == null) return;

        var motor = networkManager.IsClient ? LocalMotor() : null;
        if (motor != null && motor.ControlsCaptured)
        {
            GUI.Label(new Rect(12, 12, 320, 24), "WASD  Move   |   Mouse  Look   |   Esc  Menu");
            return;
        }

        GUILayout.BeginArea(new Rect(12, 12, 280, 160), GUI.skin.box);
        GUILayout.Label("CONTAINMENT SHIFT  /  ANNEX");

        if (!networkManager.IsListening)
        {
            if (FindFirstObjectByType<FieldShift>())
            {
                if (GUILayout.Button("Start Solo")) StartHost(true);
                if (GUILayout.Button("Host Crew")) StartHost(false);
            }
            else if (GUILayout.Button("Start Solo / Host")) StartHost(false);
            if (GUILayout.Button("Join Local Host"))
            {
                transport.SetConnectionData(address, (ushort)Mathf.Clamp(port, 1, 65535));
                if (!networkManager.StartClient()) Debug.LogError("StartClient failed.");
            }
        }
        else
        {
            GUILayout.Label(motor == null ? "Waiting for local player..." :
                (networkManager.IsHost ? "Session: HOST" : "Session: CLIENT"));
            if (motor != null && GUILayout.Button("Resume controls")) motor.ResumeControls();
            if (GUILayout.Button("Disconnect")) networkManager.Shutdown();
        }

        GUILayout.EndArea();
    }
}
