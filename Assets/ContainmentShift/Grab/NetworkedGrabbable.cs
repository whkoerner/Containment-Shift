using System;
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;
using NVector3 = System.Numerics.Vector3;

namespace ContainmentShift.Grab
{
    /// <summary>Replicated lease state. The host is the only writer.</summary>
    public struct GrabState : INetworkSerializable, IEquatable<GrabState>
    {
        public ulong Holder;      // GrabLease.NoHolder when free
        public uint Revision;
        public byte LastReason;   // ReleaseReason of the most recent release

        public void NetworkSerialize<T>(BufferSerializer<T> serializer) where T : IReaderWriter
        {
            serializer.SerializeValue(ref Holder);
            serializer.SerializeValue(ref Revision);
            serializer.SerializeValue(ref LastReason);
        }

        public bool Equals(GrabState other) => Holder == other.Holder && Revision == other.Revision && LastReason == other.LastReason;
        public override bool Equals(object obj) => obj is GrabState other && Equals(other);
        public override int GetHashCode() => unchecked((int)Revision * 397) ^ Holder.GetHashCode();
    }

    /// <summary>
    /// P01-M03-T07..T09. A host-authoritative grabbable prop.
    ///
    /// Authority: the host owns the Rigidbody (NetworkTransform in server mode plus NetworkRigidbody, so clients
    /// are kinematic and only interpolate), the holder lease (<see cref="GrabLease"/>) and every transition.
    /// Peers send revisioned grab, release and throw requests and, while holding, a look direction only.
    /// The host derives the hold point from its own copy of the holder's player and the throw velocity from
    /// bounded, host-known values; a client can never set the object's position, velocity or impulse.
    ///
    /// Structure kept small for later extensions (loot value, fragility, attachment points, cooperative carry):
    /// eligibility and lift limits come from <see cref="GrabSettings"/>, and every transition is one log line.
    /// </summary>
    [DisallowMultipleComponent]
    [RequireComponent(typeof(NetworkObject), typeof(Rigidbody))]
    public class NetworkedGrabbable : NetworkBehaviour
    {
        [Header("Eligibility")]
        [SerializeField] private bool eligible = true;
        [Tooltip("Objects heavier than this are refused as TooHeavy (cooperative carrying is a later extension).")]
        [SerializeField, Min(0.1f)] private float maxLiftMass = 25f;
        [SerializeField] private string displayName = "";

        [Header("Host validation")]
        [SerializeField, Min(0.1f)] private float maxReach = 2.5f;
        [SerializeField, Min(0f)] private float serverRangeTolerance = 1f;
        [Tooltip("Height of the player's eye above the player root. Matches CameraPivot in NetworkPlayer.prefab.")]
        [SerializeField] private float eyeHeight = 1.6f;
        [SerializeField] private LayerMask obstructionMask = ~0;

        private readonly NetworkVariable<GrabState> state = new NetworkVariable<GrabState>(
            new GrabState { Holder = GrabLease.NoHolder }, NetworkVariableReadPermission.Everyone, NetworkVariableWritePermission.Server);

        private static readonly List<NetworkedGrabbable> all = new List<NetworkedGrabbable>();
        private static readonly Dictionary<ulong, NetworkedGrabbable> heldBy = new Dictionary<ulong, NetworkedGrabbable>(); // host only
        private static readonly RaycastHit[] HitBuffer = new RaycastHit[16];

        private Rigidbody body;
        private Collider[] colliders;
        private Vector3 startPosition;
        private Quaternion startRotation;

        // host only
        private GrabLease lease;
        private readonly List<GrabRequest> pendingGrabs = new List<GrabRequest>();
        private readonly List<KeyValuePair<GrabRequest, GrabResult>> outcomes = new List<KeyValuePair<GrabRequest, GrabResult>>();
        private Vector3 holderAim;
        private bool hasHolderAim;
        private float leashSeconds;
        private Collider[] ignoredHolderColliders;

        public static IReadOnlyList<NetworkedGrabbable> All => all;
        public static GrabMotionSettings Motion = GrabMotionSettings.Default;

        public ulong Holder => state.Value.Holder;
        public uint Revision => state.Value.Revision;
        public bool IsHeld => state.Value.Holder != GrabLease.NoHolder;
        public bool IsHeldByLocal => IsSpawned && IsHeld && state.Value.Holder == NetworkManager.LocalClientId;
        public ReleaseReason LastReleaseReason => (ReleaseReason)state.Value.LastReason;
        public float Mass => body != null ? body.mass : 0f;
        public bool Eligible => eligible;
        public bool Liftable => eligible && Mass <= maxLiftMass;
        public float MaxReach => maxReach;
        public Func<bool> CanGrab { private get; set; }
        public string DisplayName => string.IsNullOrEmpty(displayName) ? name : displayName;
        public Rigidbody Body => body;

        /// <summary>Last explicit rejection this peer received from the host (for prompts, HUD and tests).</summary>
        public GrabResult LastRejection { get; private set; } = GrabResult.Accepted;
        public int RejectionCount { get; private set; }
        public static event Action<NetworkedGrabbable, GrabResult> AnyRejected;

        private void Awake()
        {
            body = GetComponent<Rigidbody>();
            colliders = GetComponentsInChildren<Collider>();
            startPosition = transform.position;
            startRotation = transform.rotation;
        }

        private void OnEnable() { if (!all.Contains(this)) all.Add(this); }
        private void OnDisable() { all.Remove(this); }

        public override void OnNetworkSpawn()
        {
            state.OnValueChanged += HandleStateChanged;
            if (IsServer)
            {
                var settings = GrabSettings.Default(body.mass);
                settings.MaxReach = maxReach;
                settings.RangeTolerance = serverRangeTolerance;
                settings.MaxLiftMass = maxLiftMass;
                settings.Eligible = eligible;
                lease = new GrabLease(settings);
                ForgetHolder();
                // A new session starts from the authored pose with no holder (restart clears obsolete ownership).
                RestoreAuthoredPose();
                state.Value = new GrabState { Holder = GrabLease.NoHolder, Revision = 0, LastReason = (byte)ReleaseReason.Reset };
                NetworkManager.OnClientDisconnectCallback += HandleClientDisconnect;
            }
            Log("spawned");
        }

        public override void OnNetworkDespawn()
        {
            state.OnValueChanged -= HandleStateChanged;
            if (IsServer)
            {
                if (NetworkManager != null) NetworkManager.OnClientDisconnectCallback -= HandleClientDisconnect;
                ForgetHolder();
            }
            lease = null;
            pendingGrabs.Clear();
        }

        public void ResetForShift()
        {
            if (!IsServer || lease == null) return;
            ForgetHolder();
            pendingGrabs.Clear();
            hasHolderAim = false;
            leashSeconds = 0f;
            lease.Reset(unchecked(lease.Revision + 1u));
            RestoreAuthoredPose();
            GetComponent<Unity.Netcode.Components.NetworkTransform>()?.Teleport(startPosition, startRotation, transform.localScale);
            Publish();
        }

        private void RestoreAuthoredPose()
        {
            body.linearVelocity = Vector3.zero;
            body.angularVelocity = Vector3.zero;
            body.useGravity = true;
            transform.SetPositionAndRotation(startPosition, startRotation);
            body.position = startPosition;
            body.rotation = startRotation;
        }

        // ------------------------------------------------------------------ requests (any peer)

        public bool RequestGrab()
        {
            if (!IsSpawned) return false;
            uint rev = state.Value.Revision;
            if (IsServer) EnqueueGrab(NetworkManager.LocalClientId, rev);
            else GrabRpc(rev);
            return true;
        }

        public bool RequestRelease() => RequestEnd(false);
        public bool RequestThrow() => RequestEnd(true);

        private bool RequestEnd(bool thrown)
        {
            if (!IsSpawned) return false;
            uint rev = state.Value.Revision;
            if (IsServer) HandleEnd(NetworkManager.LocalClientId, rev, thrown);
            else EndRpc(rev, thrown);
            return true;
        }

        /// <summary>Holder's look direction. Only a direction: the host supplies the eye position from its own copy of the player.</summary>
        public void SubmitAim(Vector3 direction)
        {
            if (!IsSpawned) return;
            if (IsServer) HandleAim(NetworkManager.LocalClientId, state.Value.Revision, direction);
            else AimRpc(direction, state.Value.Revision);
        }

        /// <summary>Test hook: send a request with an explicit (possibly stale) revision, as a buggy or malicious client could.</summary>
        public void RequestWithRevision(bool grab, uint revision, bool thrown = false)
        {
            if (!IsSpawned) return;
            if (grab) { if (IsServer) EnqueueGrab(NetworkManager.LocalClientId, revision); else GrabRpc(revision); }
            else { if (IsServer) HandleEnd(NetworkManager.LocalClientId, revision, thrown); else EndRpc(revision, thrown); }
        }

        [Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone)]
        private void GrabRpc(uint expectedRevision, RpcParams rpcParams = default) => EnqueueGrab(rpcParams.Receive.SenderClientId, expectedRevision);

        [Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone)]
        private void EndRpc(uint expectedRevision, bool thrown, RpcParams rpcParams = default) => HandleEnd(rpcParams.Receive.SenderClientId, expectedRevision, thrown);

        [Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone, Delivery = RpcDelivery.Unreliable)]
        private void AimRpc(Vector3 direction, uint expectedRevision, RpcParams rpcParams = default) => HandleAim(rpcParams.Receive.SenderClientId, expectedRevision, direction);

        [Rpc(SendTo.SpecifiedInParams)]
        private void RejectedRpc(byte result, uint revisionAtHost, RpcParams rpcParams)
        {
            LastRejection = (GrabResult)result;
            RejectionCount++;
            Debug.Log($"[Grab] rejected-notice obj={name} client={NetworkManager.LocalClientId} reason={LastRejection} hostRev={revisionAtHost}");
            AnyRejected?.Invoke(this, LastRejection);
        }

        // ------------------------------------------------------------------ host

        private void EnqueueGrab(ulong sender, uint expectedRevision)
        {
            if (!IsServer || lease == null || CanGrab?.Invoke() == false) return;
            var request = new GrabRequest { Sender = sender, ExpectedRevision = expectedRevision };
            if (NetworkManager.ConnectedClients.TryGetValue(sender, out NetworkClient client) && client.PlayerObject != null)
            {
                request.SenderKnown = true;
                Vector3 eye = client.PlayerObject.transform.position + Vector3.up * eyeHeight;
                request.Distance = DistanceTo(eye, out Vector3 nearest);
                request.LineClear = LineIsClear(eye, nearest, client.PlayerObject);
                request.SenderHoldsOther = heldBy.TryGetValue(sender, out NetworkedGrabbable other) && other != null && other != this;
            }
            pendingGrabs.Add(request);
        }

        // Requests that reached the host in the same frame are arbitrated together (lowest client id first).
        private void Update()
        {
            if (!IsServer || lease == null || pendingGrabs.Count == 0) return;
            if (CanGrab?.Invoke() == false)
            {
                pendingGrabs.Clear();
                return;
            }
            bool contested = pendingGrabs.Count > 1;
            GrabArbiter.Resolve(lease, pendingGrabs, NetworkManager.ServerTime.Time, outcomes);
            foreach (var o in outcomes)
            {
                if (o.Value == GrabResult.Accepted) BeginHold(o.Key.Sender);
                else Reject(o.Key.Sender, o.Key.ExpectedRevision, o.Value, (contested ? "sameFrame " : "") + "distance=" + o.Key.Distance.ToString("F2"));
            }
            outcomes.Clear();
        }

        private void HandleEnd(ulong sender, uint expectedRevision, bool thrown)
        {
            if (!IsServer || lease == null) return;
            GrabResult result = lease.TryRelease(sender, expectedRevision, thrown, NetworkManager.ServerTime.Time);
            if (result != GrabResult.Accepted) { Reject(sender, expectedRevision, result, thrown ? "throw" : "release"); return; }
            Vector3 aim = hasHolderAim ? holderAim : FallbackAim(sender);
            EndHold(sender);
            if (thrown)
            {
                NVector3 v = GrabMotion.ThrowVelocity(ToN(aim), ToN(body.linearVelocity), body.mass, Motion);
                body.linearVelocity = ToU(v);
            }
            Publish();
        }

        private void HandleAim(ulong sender, uint expectedRevision, Vector3 direction)
        {
            if (!IsServer || lease == null) return;
            GrabResult r = lease.CheckAim(sender, expectedRevision, ToN(direction));
            if (r == GrabResult.Accepted) { holderAim = direction.normalized; hasHolderAim = true; }
            // Aims are unreliable and keep arriving for a moment after a release (NotHolder / StaleRevision): drop them
            // silently. Only a malformed direction from the current holder is worth an explicit rejection.
            else if (r == GrabResult.InvalidAim) Reject(sender, expectedRevision, r, "aim");
        }

        private void HandleClientDisconnect(ulong clientId)
        {
            if (!IsServer || lease == null || lease.Holder != clientId) return;
            EndHold(clientId);
            lease.ForceRelease(ReleaseReason.Disconnected, NetworkManager.ServerTime.Time);
            Publish();
        }

        private void BeginHold(ulong holder)
        {
            heldBy[holder] = this;
            hasHolderAim = false;
            leashSeconds = 0f;
            body.useGravity = false;
            body.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic; // swept, so a fast carry does not tunnel through walls
            body.WakeUp();
            IgnoreHolder(holder, true);
            Publish();
        }

        private void EndHold(ulong holder)
        {
            IgnoreHolder(holder, false);
            if (heldBy.TryGetValue(holder, out NetworkedGrabbable g) && g == this) heldBy.Remove(holder);
            hasHolderAim = false;
            body.useGravity = true;
            body.angularVelocity = Vector3.ClampMagnitude(body.angularVelocity, 10f);
            body.WakeUp();
        }

        private void ForgetHolder()
        {
            var stale = new List<ulong>();
            foreach (var kv in heldBy) if (kv.Value == this || kv.Value == null) stale.Add(kv.Key);
            foreach (ulong k in stale) heldBy.Remove(k);
            IgnoreHolderColliders(false);
        }

        private void FixedUpdate()
        {
            if (!IsServer || lease == null || !lease.IsHeld) return;
            ulong holder = lease.Holder;
            if (!NetworkManager.ConnectedClients.TryGetValue(holder, out NetworkClient client) || client.PlayerObject == null)
            {
                HandleClientDisconnect(holder); // the player object is gone even if the disconnect callback has not run yet
                return;
            }
            Transform player = client.PlayerObject.transform;
            Vector3 eye = player.position + Vector3.up * eyeHeight;
            Vector3 aim = hasHolderAim ? holderAim : player.forward;
            Vector3 target = ToU(GrabMotion.HoldTarget(ToN(eye), ToN(aim), Motion.HoldDistance));
            float separation = Vector3.Distance(body.position, target);
            if (GrabMotion.LeashBroken(separation, Time.fixedDeltaTime, ref leashSeconds, Motion))
            {
                EndHold(holder);
                lease.ForceRelease(ReleaseReason.LostReach, NetworkManager.ServerTime.Time);
                Publish();
                return;
            }
            body.linearVelocity = ToU(GrabMotion.HoldVelocity(ToN(body.position), ToN(target), body.mass, Motion));
            body.angularVelocity *= 0.85f; // settle spin while carried
        }

        private void Publish()
        {
            state.Value = new GrabState { Holder = lease.Holder, Revision = lease.Revision, LastReason = (byte)lease.LastReleaseReason };
        }

        private void Reject(ulong sender, uint expectedRevision, GrabResult result, string detail)
        {
            Debug.Log($"[Grab] reject obj={name} from={sender} expectedRev={expectedRevision} currentRev={state.Value.Revision} holder={HolderText(state.Value.Holder)} reason={result} {detail}");
            if (NetworkManager.ConnectedClients.ContainsKey(sender))
                RejectedRpc((byte)result, state.Value.Revision, RpcTarget.Single(sender, RpcTargetUse.Temp));
        }

        private Vector3 FallbackAim(ulong sender) =>
            NetworkManager.ConnectedClients.TryGetValue(sender, out NetworkClient c) && c.PlayerObject != null ? c.PlayerObject.transform.forward : transform.forward;

        private void IgnoreHolder(ulong holder, bool ignore)
        {
            if (!ignore) { IgnoreHolderColliders(false); return; }
            if (!NetworkManager.ConnectedClients.TryGetValue(holder, out NetworkClient c) || c.PlayerObject == null) return;
            ignoredHolderColliders = c.PlayerObject.GetComponentsInChildren<Collider>();
            IgnoreHolderColliders(true);
        }

        private void IgnoreHolderColliders(bool ignore)
        {
            if (ignoredHolderColliders == null) return;
            foreach (Collider mine in colliders)
                foreach (Collider theirs in ignoredHolderColliders)
                    if (mine != null && theirs != null) Physics.IgnoreCollision(mine, theirs, ignore);
            if (!ignore) ignoredHolderColliders = null;
        }

        private float DistanceTo(Vector3 eye, out Vector3 nearest)
        {
            nearest = transform.position;
            float best = float.PositiveInfinity;
            foreach (Collider c in colliders)
            {
                if (c == null || !c.enabled) continue;
                Vector3 p = c is MeshCollider mesh && !mesh.convex ? c.bounds.ClosestPoint(eye) : c.ClosestPoint(eye);
                float d = Vector3.Distance(eye, p);
                if (d < best) { best = d; nearest = p; }
            }
            return float.IsPositiveInfinity(best) ? Vector3.Distance(eye, nearest) : best;
        }

        // True when nothing except this object, the requester or another player lies between the eye and the object.
        private bool LineIsClear(Vector3 from, Vector3 to, NetworkObject requester)
        {
            Vector3 delta = to - from;
            float length = delta.magnitude;
            const float surfaceSkin = 0.05f;
            if (length <= surfaceSkin) return true;
            int count = Physics.RaycastNonAlloc(from, delta / length, HitBuffer, length - surfaceSkin, obstructionMask, QueryTriggerInteraction.Ignore);
            if (count >= HitBuffer.Length) return false;
            for (int i = 0; i < count; i++)
            {
                Collider hit = HitBuffer[i].collider;
                if (hit.GetComponentInParent<NetworkedGrabbable>() == this) continue;
                NetworkObject owner = hit.GetComponentInParent<NetworkObject>();
                if (owner != null && (owner == requester || owner.IsPlayerObject)) continue;
                return false;
            }
            return true;
        }

        // ------------------------------------------------------------------ every peer

        private void HandleStateChanged(GrabState previous, GrabState current) => Log("state");

        /// <summary>One line per state change on every peer so host and client logs can be compared revision by revision.</summary>
        public void Log(string what)
        {
            string role = IsServer ? (IsClient ? "host" : "server") : "client";
            ulong id = NetworkManager != null ? NetworkManager.LocalClientId : 0UL;
            double serverTime = NetworkManager != null ? NetworkManager.ServerTime.Time : 0.0;
            Vector3 p = transform.position;
            Debug.Log($"[Grab] {what} obj={name} role={role} client={id} holder={HolderText(state.Value.Holder)} rev={state.Value.Revision} reason={(ReleaseReason)state.Value.LastReason} pos={p.x:F3},{p.y:F3},{p.z:F3} serverTime={serverTime:F3}");
        }

        public static string HolderText(ulong holder) => holder == GrabLease.NoHolder ? "none" : holder.ToString();

        private static NVector3 ToN(Vector3 v) => new NVector3(v.x, v.y, v.z);
        private static Vector3 ToU(NVector3 v) => new Vector3(v.X, v.Y, v.Z);
    }
}
