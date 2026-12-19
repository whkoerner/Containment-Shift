using System;
using Unity.Netcode;
using UnityEngine;

namespace ContainmentShift.Door
{
    /// <summary>Replicated door state. The host is the only writer.</summary>
    public struct DoorState : INetworkSerializable, IEquatable<DoorState>
    {
        public bool IsOpen;
        public uint Revision;

        public void NetworkSerialize<T>(BufferSerializer<T> serializer) where T : IReaderWriter
        {
            serializer.SerializeValue(ref IsOpen);
            serializer.SerializeValue(ref Revision);
        }

        public bool Equals(DoorState other) => IsOpen == other.IsOpen && Revision == other.Revision;
        public override bool Equals(object obj) => obj is DoorState other && Equals(other);
        public override int GetHashCode() => unchecked((int)Revision * 397) ^ (IsOpen ? 1 : 0);
    }

    /// <summary>
    /// P01-M03-T06. One door whose open/closed state is owned by the host.
    ///
    /// Any peer calls <see cref="RequestToggle"/>. The host checks the request (sender has a player,
    /// revision is current, cooldown, distance, line of sight) in <see cref="DoorModel"/> and, only if
    /// it passes, writes the new <see cref="DoorState"/>. Every peer, including late joiners, renders
    /// the replicated state; nothing local ever opens the door. The hinge animation follows the
    /// pose logic of the nested prototype's PrototypeDoor (main: UnityProject/.../PrototypeDoor.cs).
    /// </summary>
    [DisallowMultipleComponent]
    [RequireComponent(typeof(NetworkObject))]
    public class NetworkedDoor : NetworkBehaviour
    {
        [Header("Pose")]
        [Tooltip("Rotates around its local Y axis. Defaults to this transform.")]
        [SerializeField] private Transform hinge;
        [Tooltip("Negative swings the panel toward +Z when the hinge is on the left of a viewer looking down +Z.")]
        [SerializeField] private float openingDegrees = -95f;
        [SerializeField, Min(1f)] private float degreesPerSecond = 135f;
        [SerializeField] private bool startsOpen;

        [Header("Host validation")]
        [Tooltip("Fallback point used only if the door has no enabled collider. Otherwise the host measures to the nearest point on the door's colliders.")]
        [SerializeField] private Transform interactionPoint;
        [Tooltip("Range the local prompt uses. Keep equal to NetworkedDoorUser.maxDistance.")]
        [SerializeField, Min(0.1f)] private float interactionRange = 2.5f;
        [Tooltip("Extra metres the host allows for network delay between the player's view and the host's copy of the player.")]
        [SerializeField, Min(0f)] private float serverRangeTolerance = 1f;
        [Tooltip("Height of the player's eye above the player root. Matches CameraPivot in NetworkPlayer.prefab.")]
        [SerializeField] private float eyeHeight = 1.6f;
        [SerializeField, Min(0f)] private float minToggleSeconds = 0.35f;
        [SerializeField] private LayerMask obstructionMask = ~0;

        private readonly NetworkVariable<DoorState> state = new NetworkVariable<DoorState>(
            default, NetworkVariableReadPermission.Everyone, NetworkVariableWritePermission.Server);

        private static readonly RaycastHit[] HitBuffer = new RaycastHit[16];

        private DoorModel model;          // host only
        private Collider[] doorColliders;
        private Quaternion closedRotation;
        private bool snapPending;

        public bool IsOpen => state.Value.IsOpen;
        public uint Revision => state.Value.Revision;
        public Func<bool> CanToggle { private get; set; }
        public string Prompt => IsOpen ? "close door" : "open door";
        public Vector3 InteractionPosition => (interactionPoint != null ? interactionPoint : transform).position;

        private Transform Hinge => hinge != null ? hinge : transform;

        private void Awake()
        {
            closedRotation = Hinge.localRotation;
            doorColliders = GetComponentsInChildren<Collider>();
        }

        public override void OnNetworkSpawn()
        {
            state.OnValueChanged += HandleStateChanged;

            if (IsServer)
            {
                model = new DoorModel(startsOpen, minToggleSeconds);
                state.Value = new DoorState { IsOpen = model.IsOpen, Revision = model.Revision };
            }

            snapPending = true; // joining mid-game shows the current pose at once instead of swinging from closed
            Log("spawned");
        }

        public override void OnNetworkDespawn()
        {
            state.OnValueChanged -= HandleStateChanged;
            model = null;
        }

        /// <summary>Ask the host to toggle. Safe to call from any peer; returns false if not spawned.</summary>
        public bool RequestToggle()
        {
            if (!IsSpawned) return false;

            uint seenRevision = state.Value.Revision;
            if (IsServer) HandleToggleRequest(NetworkManager.LocalClientId, seenRevision);
            else RequestToggleRpc(seenRevision);
            return true;
        }

        [Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone)]
        private void RequestToggleRpc(uint expectedRevision, RpcParams rpcParams = default)
        {
            HandleToggleRequest(rpcParams.Receive.SenderClientId, expectedRevision);
        }

        private void HandleToggleRequest(ulong senderClientId, uint expectedRevision)
        {
            if (!IsServer || model == null || CanToggle?.Invoke() == false) return;

            if (!NetworkManager.ConnectedClients.TryGetValue(senderClientId, out NetworkClient client) ||
                client.PlayerObject == null)
            {
                LogReject(senderClientId, expectedRevision, "UnknownSender");
                return;
            }

            // The player aims at the panel's surface, so range and line of sight are measured to the nearest
            // point on the door, not its centre (a corner hit can be 1.6 m from the centre of a 2 x 2.6 m panel).
            Vector3 eye = client.PlayerObject.transform.position + Vector3.up * eyeHeight;
            float distance = DistanceToDoor(eye, out Vector3 nearest);
            bool lineClear = LineIsClear(eye, nearest);

            DoorRequestResult result = model.TryToggle(expectedRevision, NetworkManager.ServerTime.Time,
                distance, interactionRange + serverRangeTolerance, lineClear);

            if (result != DoorRequestResult.Accepted)
            {
                LogReject(senderClientId, expectedRevision, result + " distance=" + distance.ToString("F2"));
                return;
            }

            state.Value = new DoorState { IsOpen = model.IsOpen, Revision = model.Revision };
        }

        public void ResetForShift()
        {
            if (!IsServer || model == null) return;
            model = new DoorModel(startsOpen, minToggleSeconds, unchecked(model.Revision + 1u));
            state.Value = new DoorState { IsOpen = model.IsOpen, Revision = model.Revision };
        }

        private float DistanceToDoor(Vector3 eye, out Vector3 nearest)
        {
            nearest = InteractionPosition;
            float best = float.PositiveInfinity;
            foreach (Collider c in doorColliders)
            {
                if (c == null || !c.enabled) continue;
                Vector3 p = c is MeshCollider mesh && !mesh.convex ? c.bounds.ClosestPoint(eye) : c.ClosestPoint(eye);
                float d = Vector3.Distance(eye, p);
                if (d < best) { best = d; nearest = p; }
            }
            return float.IsPositiveInfinity(best) ? Vector3.Distance(eye, nearest) : best;
        }

        // True when nothing except this door or a player is between the eye and the door.
        private bool LineIsClear(Vector3 from, Vector3 to)
        {
            Vector3 delta = to - from;
            float length = delta.magnitude;
            const float surfaceSkin = 0.05f; // stop just short of the door so a wall touching its edge is not counted as in the way
            if (length <= surfaceSkin) return true;

            int count = Physics.RaycastNonAlloc(from, delta / length, HitBuffer, length - surfaceSkin, obstructionMask,
                QueryTriggerInteraction.Ignore);
            if (count >= HitBuffer.Length) return false; // too cluttered to judge; refuse rather than guess

            for (int i = 0; i < count; i++)
            {
                Collider hit = HitBuffer[i].collider;
                if (hit.GetComponentInParent<NetworkedDoor>() == this) continue;
                NetworkObject owner = hit.GetComponentInParent<NetworkObject>();
                if (owner != null && owner.IsPlayerObject) continue; // a teammate in the way never locks a door
                return false;
            }
            return true;
        }

        /// <summary>Degrees between the hinge's current pose and the pose the replicated state calls for. Used by tests.</summary>
        public float PoseErrorDegrees()
        {
            Quaternion target = closedRotation * Quaternion.Euler(0f, state.Value.IsOpen ? openingDegrees : 0f, 0f);
            return Quaternion.Angle(Hinge.localRotation, target);
        }

        private void HandleStateChanged(DoorState previous, DoorState current) => Log("state");

        private void Update()
        {
            Quaternion target = closedRotation * Quaternion.Euler(0f, state.Value.IsOpen ? openingDegrees : 0f, 0f);
            if (snapPending)
            {
                Hinge.localRotation = target;
                snapPending = false;
                return;
            }
            Hinge.localRotation = Quaternion.RotateTowards(Hinge.localRotation, target, degreesPerSecond * Time.deltaTime);
        }

        // One line per state change on every peer, so the host and client logs can be compared revision by revision.
        private void Log(string what)
        {
            string role = IsServer ? (IsClient ? "host" : "server") : "client";
            ulong id = NetworkManager != null ? NetworkManager.LocalClientId : 0UL;
            double serverTime = NetworkManager != null ? NetworkManager.ServerTime.Time : 0.0;
            Debug.Log($"[Door] {what} door={name} role={role} client={id} open={state.Value.IsOpen} rev={state.Value.Revision} serverTime={serverTime:F3}");
        }

        private void LogReject(ulong sender, uint expectedRevision, string reason)
        {
            Debug.Log($"[Door] reject door={name} from={sender} expectedRev={expectedRevision} currentRev={state.Value.Revision} reason={reason}");
        }
    }
}
