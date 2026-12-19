# Multiplayer entity authority
Owner-supplied experimental research; not compiled or tested. Examples target Netcode for GameObjects (not directly Mirror-compatible).

Server-authoritative Sound Hunters and Gaze-Locked entities: run NavMeshAgent and sensors on server/host; synchronize position, rotation and animation via NetworkTransform and NetworkAnimator.
Mimics: server-owned NetworkVariable<bool> for revealed state, client visual presentation.
Hallucinations: local-only prefab without NetworkObject; one player sees what teammates cannot.

## SoundEmitter.cs and MultiplayerSoundHunter.cs
```csharp
using System;
using UnityEngine;
using UnityEngine.AI;
using Unity.Netcode;

// 1. Attach to players, doors, and throwable props
public class SoundEmitter : MonoBehaviour
{
    public static event Action<Vector3, float> OnNoiseEmitted;

    public static void EmitNoise(Vector3 position, float radius)
    {
        OnNoiseEmitted?.Invoke(position, radius);
    }

    // Call this from your proximity voice chat script when mic amplitude > threshold
    public void OnPlayerSpeak(float micVolume)
    {
        if (micVolume > 0.15f)
            EmitNoise(transform.position, micVolume * 18f);
    }
}

// 2. Attach to your Sound Hunter monster (Server-Authoritative)
public class MultiplayerSoundHunter : NetworkBehaviour
{
    public NavMeshAgent agent;
    public float hearingMultiplier = 1.0f;
    public float investigateSpeed = 5.5f;

    public override void OnNetworkSpawn()
    {
        if (IsServer)
            SoundEmitter.OnNoiseEmitted += HandleNoiseHeard;
    }

    public override void OnNetworkDespawn()
    {
        if (IsServer)
            SoundEmitter.OnNoiseEmitted -= HandleNoiseHeard;
    }

    void HandleNoiseHeard(Vector3 soundOrigin, float soundRadius)
    {
        float dist = Vector3.Distance(transform.position, soundOrigin);
        if (dist <= soundRadius * hearingMultiplier)
        {
            agent.speed = investigateSpeed;
            agent.SetDestination(soundOrigin);
        }
    }
}
```

## MultiplayerGazeEntity.cs
```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AI;
using Unity.Netcode;

public class MultiplayerGazeEntity : NetworkBehaviour
{
    public NavMeshAgent agent;
    public Collider entityCollider;
    public LayerMask obstacleMask;
    public float moveSpeed = 6.5f;

    // Register all active player cameras in a static list when players spawn
    public static List<Camera> ActivePlayerCameras = new List<Camera>();

    void Update()
    {
        if (!IsServer) return;

        bool isWatchedByAnyPlayer = IsVisibleToAnyCamera();

        if (isWatchedByAnyPlayer)
        {
            agent.isStopped = true;
            agent.velocity = Vector3.zero;
        }
        else
        {
            agent.isStopped = false;
            agent.speed = moveSpeed;
            Transform nearest = GetNearestPlayer();
            if (nearest != null)
                agent.SetDestination(nearest.position);
        }
    }

    bool IsVisibleToAnyCamera()
    {
        Bounds bounds = entityCollider.bounds;

        foreach (Camera cam in ActivePlayerCameras)
        {
            if (cam == null) continue;

            // 1. Check if entity bounds are inside this player's camera frustum
            Plane[] frustumPlanes = GeometryUtility.CalculateFrustumPlanes(cam);
            if (!GeometryUtility.TestPlanesAABB(frustumPlanes, bounds))
                continue;

            // 2. Check if a wall blocks this player's line of sight
            Vector3 dir = bounds.center - cam.transform.position;
            if (!Physics.Raycast(cam.transform.position, dir.normalized, dir.magnitude, obstacleMask))
                return true; // At least one player sees the entity
        }
        return false;
    }

    Transform GetNearestPlayer()
    {
        Transform best = null;
        float minDist = Mathf.Infinity;
        foreach (Camera cam in ActivePlayerCameras)
        {
            if (cam == null) continue;
            float d = Vector3.Distance(transform.position, cam.transform.position);
            if (d < minDist) { minDist = d; best = cam.transform; }
        }
        return best;
    }
}
```
Owner note: dedicated/headless servers need replicated head/camera pose rather than client Camera objects; candidate cone check Vector3.Angle(head.forward, dir) < 55f plus raycast.

## MultiplayerMimic.cs
```csharp
using UnityEngine;
using Unity.Netcode;

public class MultiplayerMimic : NetworkBehaviour
{
    public GameObject disguiseVisuals; // Chair, chest, or cloned teammate mesh
    public GameObject monsterVisuals;  // Your transformed horror rig
    public float triggerDistance = 2.5f;

    public NetworkVariable<bool> isRevealed = new NetworkVariable<bool>(false);

    public override void OnNetworkSpawn()
    {
        isRevealed.OnValueChanged += (oldVal, newVal) => ApplyMimicState(newVal);
        ApplyMimicState(isRevealed.Value);
    }

    void Update()
    {
        if (!IsServer || isRevealed.Value) return;

        // Reveal when any player walks too close to the disguised prop
        foreach (Camera cam in MultiplayerGazeEntity.ActivePlayerCameras)
        {
            if (cam != null && Vector3.Distance(transform.position, cam.transform.position) <= triggerDistance)
            {
                isRevealed.Value = true;
                break;
            }
        }
    }

    void ApplyMimicState(bool revealed)
    {
        disguiseVisuals.SetActive(!revealed);
        monsterVisuals.SetActive(revealed);
    }
}
```

## ClientHallucination.cs
```csharp
using UnityEngine;

public class ClientHallucination : MonoBehaviour
{
    public Camera localPlayerCam;
    public float vanishLookAngle = 18f; // Vanishes the moment the player looks directly at it
    public float maxLifetime = 6f;

    void Start()
    {
        if (localPlayerCam == null) localPlayerCam = Camera.main;
        Destroy(gameObject, maxLifetime);
    }

    void Update()
    {
        if (localPlayerCam == null) return;

        // Always stare at the haunted player
        transform.LookAt(new Vector3(localPlayerCam.transform.position.x, transform.position.y, localPlayerCam.transform.position.z));

        // Poof out of existence when spotted directly
        Vector3 dirToGhost = (transform.position + Vector3.up - localPlayerCam.transform.position).normalized;
        float angle = Vector3.Angle(localPlayerCam.transform.forward, dirToGhost);

        if (angle < vanishLookAngle)
        {
            // Optional: play brief whisper or static burst here before destroying
            Destroy(gameObject);
        }
    }
}
```

## Review notes (not tested)
- Static event buses are process-local, not network transports. Server should derive gameplay noise from validated actions; optional microphone amplitude reports need consent, clamping, rate limits and sender validation. No raw voice recording required.
- Use authoritative living-player registry and validated replicated view poses, not static client Camera list. Handle disconnects, respawns, spectators and latency. Frustum overlap is not sufficient for actual visibility.
- Validate NavMesh readiness, destinations and path status; disable client-side movement authority; avoid per-frame unnecessary path requests.
- Mimic subscription should use named handler and unsubscribe on despawn; synchronize authoritative collision and interaction state, not just visuals. Test late join.
- Hallucinations must not affect authoritative collision, damage or navigation; bind local owned camera explicitly and validate spawn clearance and occlusion.
- Verify current project networking stack and package versions; do not introduce competing architecture. Test host, dedicated server, multiple clients, late join and disconnect.
- Submission ends with an incomplete phrase ("If you"); no missing content inferred.
