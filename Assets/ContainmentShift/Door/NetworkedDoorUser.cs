using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;

namespace ContainmentShift.Door
{
    /// <summary>
    /// Local-only helper placed once in the scene (not on the player prefab, so shared player files stay
    /// untouched). Looks along the local player's camera, shows a prompt and sends E presses to the door.
    /// It never changes door state itself and does nothing while the session menu has the cursor free.
    /// </summary>
    public sealed class NetworkedDoorUser : MonoBehaviour
    {
        [Tooltip("Keep equal to the door's interactionRange.")]
        [SerializeField, Min(0.1f)] private float maxDistance = 2.5f;
        [Tooltip("Door whose state the corner readout shows. Optional; falls back to the first door found.")]
        [SerializeField] private NetworkedDoor hudDoor;

        private NetworkedDoor aimedDoor;
        private NetworkObject cachedPlayer;
        private Camera cachedCamera;
        private GUIStyle centerStyle;
        private float nextDoorSearchTime;

        private void Update()
        {
            aimedDoor = null;

            if (hudDoor == null && Time.unscaledTime >= nextDoorSearchTime)
            {
                nextDoorSearchTime = Time.unscaledTime + 1f;
                hudDoor = FindFirstObjectByType<NetworkedDoor>();
            }

            NetworkManager manager = NetworkManager.Singleton;
            if (manager == null || !manager.IsClient || manager.LocalClient == null) return;
            NetworkObject player = manager.LocalClient.PlayerObject;
            if (player == null) return;

            if (player != cachedPlayer || cachedCamera == null)
            {
                cachedPlayer = player;
                cachedCamera = player.GetComponentInChildren<Camera>();
            }
            if (cachedCamera == null || !cachedCamera.enabled) return;

            // The motor locks the cursor while the player has control and frees it for the session menu.
            if (Cursor.lockState != CursorLockMode.Locked) return;

            Transform view = cachedCamera.transform;
            if (Physics.Raycast(view.position, view.forward, out RaycastHit hit, maxDistance, ~0, QueryTriggerInteraction.Ignore))
                aimedDoor = hit.collider.GetComponentInParent<NetworkedDoor>();

            if (aimedDoor != null && aimedDoor.IsSpawned &&
                Keyboard.current != null && Keyboard.current.eKey.wasPressedThisFrame)
            {
                aimedDoor.RequestToggle();
            }
        }

        private void OnGUI()
        {
            if (hudDoor != null && hudDoor.IsSpawned)
                GUI.Label(new Rect(12, Screen.height - 32, 320, 24),
                    $"DOOR  {(hudDoor.IsOpen ? "OPEN" : "CLOSED")}  rev {hudDoor.Revision}");

            if (aimedDoor == null || !aimedDoor.IsSpawned) return;
            if (centerStyle == null)
                centerStyle = new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, fontSize = 18 };
            GUI.Label(new Rect(Screen.width * 0.5f - 200f, Screen.height * 0.62f, 400f, 28f),
                $"[E] {aimedDoor.Prompt}", centerStyle);
        }
    }
}
