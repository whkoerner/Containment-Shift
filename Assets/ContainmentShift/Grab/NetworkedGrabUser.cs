using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;

namespace ContainmentShift.Grab
{
    /// <summary>
    /// Local-only helper placed once in a scene (not on the shared player prefab). Looks along the local player's
    /// camera, shows a prompt, and turns input into requests: E grabs or drops, F or the left mouse button throws.
    /// While holding it streams the look direction to the host. It never moves an object itself, and it does
    /// nothing while the session menu has freed the cursor (same rule as NetworkedDoorUser).
    /// </summary>
    public sealed class NetworkedGrabUser : MonoBehaviour
    {
        [SerializeField, Min(0.1f)] private float maxDistance = 2.5f;
        [SerializeField, Min(1f)] private float aimSendHz = 20f;
        [SerializeField] private bool showHud = true;

        private NetworkedGrabbable aimed;
        private NetworkedGrabbable held;
        private NetworkObject cachedPlayer;
        private Camera cachedCamera;
        private float nextAimSend;
        private string feedback = "";
        private float feedbackUntil;
        private GUIStyle centerStyle;

        public NetworkedGrabbable Aimed => aimed;
        public NetworkedGrabbable Held => held;

        /// <summary>When false (scripted tests), input is ignored but aim streaming still follows the camera.</summary>
        public bool AcceptInput { get; set; } = true;

        private void OnEnable() => NetworkedGrabbable.AnyRejected += HandleRejected;
        private void OnDisable() => NetworkedGrabbable.AnyRejected -= HandleRejected;

        private void Update()
        {
            aimed = null;
            held = null;
            NetworkManager manager = NetworkManager.Singleton;
            if (manager == null || !manager.IsClient || manager.LocalClient == null) return;
            NetworkObject player = manager.LocalClient.PlayerObject;
            if (player == null) return;
            if (player != cachedPlayer || cachedCamera == null)
            {
                cachedPlayer = player;
                cachedCamera = player.GetComponentInChildren<Camera>();
            }
            if (cachedCamera == null) return;

            foreach (NetworkedGrabbable g in NetworkedGrabbable.All)
                if (g.IsHeldByLocal) { held = g; break; }

            Transform view = cachedCamera.transform;
            if (held != null && Time.unscaledTime >= nextAimSend)
            {
                nextAimSend = Time.unscaledTime + 1f / aimSendHz;
                held.SubmitAim(view.forward);
            }

            // The motor locks the cursor while the player has control and frees it for the session menu.
            if (!cachedCamera.enabled || Cursor.lockState != CursorLockMode.Locked) return;

            RaycastHit[] hits = Physics.RaycastAll(view.position, view.forward, maxDistance, ~0, QueryTriggerInteraction.Ignore);
            float best = float.PositiveInfinity;
            foreach (RaycastHit hit in hits)
            {
                if (hit.distance >= best) continue;
                NetworkObject owner = hit.collider.GetComponentInParent<NetworkObject>();
                if (owner == player) continue;
                NetworkedGrabbable g = hit.collider.GetComponentInParent<NetworkedGrabbable>();
                if (g != null && g == held) continue;
                best = hit.distance;
                aimed = g; // null when the nearest thing is a wall, so props behind walls are not offered
            }

            if (!AcceptInput) return;
            Keyboard kb = Keyboard.current;
            Mouse mouse = Mouse.current;
            bool interact = kb != null && kb.eKey.wasPressedThisFrame;
            bool throwPressed = (kb != null && kb.fKey.wasPressedThisFrame) || (mouse != null && mouse.leftButton.wasPressedThisFrame);

            if (held != null)
            {
                if (throwPressed) { held.SubmitAim(view.forward); held.RequestThrow(); }
                else if (interact) held.RequestRelease();
            }
            else if (interact && aimed != null && aimed.IsSpawned)
            {
                aimed.RequestGrab();
            }
        }

        private void HandleRejected(NetworkedGrabbable g, GrabResult result)
        {
            feedback = result switch
            {
                GrabResult.AlreadyHeld => "Someone else is holding that",
                GrabResult.TooHeavy => "Too heavy to lift alone",
                GrabResult.OutOfRange => "Too far away",
                GrabResult.Obstructed => "Something is in the way",
                GrabResult.HoldingOther => "Your hands are full",
                GrabResult.StaleRevision => "It moved - try again",
                _ => result.ToString(),
            };
            feedbackUntil = Time.unscaledTime + 1.5f;
        }

        private void OnGUI()
        {
            if (!showHud) return;
            if (centerStyle == null) centerStyle = new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, fontSize = 18 };
            string prompt = null;
            if (held != null) prompt = $"Holding {held.DisplayName}   [E] drop   [F / LMB] throw";
            else if (aimed != null)
            {
                if (aimed.IsHeld) prompt = $"{aimed.DisplayName} (held)";
                else if (!aimed.Liftable) prompt = $"{aimed.DisplayName} - too heavy ({aimed.Mass:F0} kg)";
                else prompt = $"[E] grab {aimed.DisplayName} ({aimed.Mass:F0} kg)";
            }
            if (prompt != null)
                GUI.Label(new Rect(Screen.width * 0.5f - 300f, Screen.height * 0.66f, 600f, 28f), prompt, centerStyle);
            if (Time.unscaledTime < feedbackUntil)
                GUI.Label(new Rect(Screen.width * 0.5f - 300f, Screen.height * 0.70f, 600f, 28f), feedback, centerStyle);
        }
    }
}
