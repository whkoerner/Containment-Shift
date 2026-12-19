using System.Collections.Generic;
using UnityEngine;

namespace ContainmentShift.Grab
{
    /// <summary>
    /// A trigger volume that reports which grabbables are inside it. Evaluated on every peer from its own copy of
    /// the scene (host: simulated bodies; clients: interpolated kinematic copies), so tests can compare the views.
    /// </summary>
    [RequireComponent(typeof(Collider))]
    public sealed class GrabDropTarget : MonoBehaviour
    {
        private readonly HashSet<NetworkedGrabbable> inside = new HashSet<NetworkedGrabbable>();
        public static GrabDropTarget Instance { get; private set; }
        public bool Contains(NetworkedGrabbable g) => inside.Contains(g);
        public int Count => inside.Count;

        private void Awake() { Instance = this; }

        private void OnTriggerEnter(Collider other)
        {
            NetworkedGrabbable g = other.GetComponentInParent<NetworkedGrabbable>();
            if (g != null && inside.Add(g)) Debug.Log($"[Grab] target-enter obj={g.name} inside={inside.Count}");
        }

        private void OnTriggerExit(Collider other)
        {
            NetworkedGrabbable g = other.GetComponentInParent<NetworkedGrabbable>();
            if (g != null && inside.Remove(g)) Debug.Log($"[Grab] target-exit obj={g.name} inside={inside.Count}");
        }
    }
}
