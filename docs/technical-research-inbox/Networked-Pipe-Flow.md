# Networked pipe and fluid flow
Owner-supplied experimental reference; uncompiled and untested. Coordinate with existing coolant simulation and procedural infrastructure work.

## PipeNode.cs
```csharp
using System.Collections.Generic;
using UnityEngine;
using Unity.Netcode;

public class PipeNode : NetworkBehaviour
{
    public enum NodeRole { StandardPipe, SourcePump, Valve, GoalTank }

    [Header("Pipe Setup")]
    public NodeRole role = NodeRole.StandardPipe;
    public List<PipeNode> connectedNeighbors = new List<PipeNode>();
    public Renderer glassFluidRenderer;
    public ParticleSystem burstLeakParticles;

    [Header("Synced State")]
    public NetworkVariable<bool> isValveOpen = new NetworkVariable<bool>(true);
    public NetworkVariable<bool> isBurst = new NetworkVariable<bool>(false);
    public NetworkVariable<float> fluidFillLevel = new NetworkVariable<float>(0f);

    private MaterialPropertyBlock _propBlock;

    void Awake() => _propBlock = new MaterialPropertyBlock();

    public override void OnNetworkSpawn()
    {
        fluidFillLevel.OnValueChanged += (_, newFill) => UpdatePipeVisuals(newFill);
        isBurst.OnValueChanged += (_, burst) =>
        {
            if (burstLeakParticles != null)
            {
                if (burst) burstLeakParticles.Play();
                else burstLeakParticles.Stop();
            }
        };

        UpdatePipeVisuals(fluidFillLevel.Value);
    }

    [ServerRpc(RequireOwnership = false)]
    public void ToggleValveServerRpc()
    {
        if (role != NodeRole.Valve) return;
        isValveOpen.Value = !isValveOpen.Value;
        PipeNetworkManager.Instance?.RecalculateFlowNetwork();
    }

    public void DamagePipeOnServer()
    {
        if (!IsServer || isBurst.Value) return;
        isBurst.Value = true;
        PipeNetworkManager.Instance?.RecalculateFlowNetwork();
    }

    void UpdatePipeVisuals(float fill)
    {
        if (glassFluidRenderer == null) return;
        glassFluidRenderer.GetPropertyBlock(_propBlock);
        _propBlock.SetFloat("_FillAmount", fill);
        glassFluidRenderer.SetPropertyBlock(_propBlock);
    }
}
```

## PipeNetworkManager.cs
```csharp
using System.Collections.Generic;
using UnityEngine;
using Unity.Netcode;

public class PipeNetworkManager : NetworkBehaviour
{
    public static PipeNetworkManager Instance;

    [Header("Network Pipes")]
    public List<PipeNode> allPipes = new List<PipeNode>();
    public float fillSpeed = 1.5f;
    public float drainSpeed = 0.8f;

    private readonly HashSet<PipeNode> _pressurizedNodes = new HashSet<PipeNode>();

    void Awake() => Instance = this;

    public override void OnNetworkSpawn()
    {
        if (IsServer) RecalculateFlowNetwork();
    }

    public void RecalculateFlowNetwork()
    {
        if (!IsServer) return;

        _pressurizedNodes.Clear();
        Queue<PipeNode> frontier = new Queue<PipeNode>();

        foreach (PipeNode node in allPipes)
        {
            if (node != null && node.role == PipeNode.NodeRole.SourcePump && !node.isBurst.Value)
            {
                _pressurizedNodes.Add(node);
                frontier.Enqueue(node);
            }
        }

        while (frontier.Count > 0)
        {
            PipeNode current = frontier.Dequeue();

            if (current.role == PipeNode.NodeRole.Valve && !current.isValveOpen.Value) continue;
            if (current.isBurst.Value) continue;

            foreach (PipeNode neighbor in current.connectedNeighbors)
            {
                if (neighbor != null && !_pressurizedNodes.Contains(neighbor))
                {
                    _pressurizedNodes.Add(neighbor);
                    frontier.Enqueue(neighbor);
                }
            }
        }
    }

    void Update()
    {
        if (!IsServer) return;

        foreach (PipeNode node in allPipes)
        {
            if (node == null) continue;

            bool hasPressure = _pressurizedNodes.Contains(node);
            float targetFill = hasPressure ? 1f : 0f;
            float rate = hasPressure ? fillSpeed : drainSpeed;

            float nextFill = Mathf.MoveTowards(node.fluidFillLevel.Value, targetFill, Time.deltaTime * rate);
            if (!Mathf.Approximately(nextFill, node.fluidFillLevel.Value))
            {
                node.fluidFillLevel.Value = nextFill;
            }
        }
    }
}
```

## Owner integration notes
- Graph nodes on straight pipes, elbows, T-junctions, valves, pumps and tanks; explicit neighbors or socket OverlapSphere discovery.
- Sight-glass windows with inner liquid cylinder, scrolling UV (_Time.y * _FlowSpeed) and _FillAmount clipping; glowing coolant, oil or blood.
- Monster sabotage via DamagePipeOnServer; steam/toxic puddles, hydraulic exit pressure loss, wrench repairs.
- 3D hiss pitch and pressure needle Quaternion.Euler(0, 0, fillLevel * -220f).
- Prefer lightweight graph simulation to full 3D fluid physics for this gameplay.

## Review notes (not tested)
- BFS implements connectivity/reachability, not quantitative pressure, flow rate, conservation, pump head, tank capacity or leak losses. Fill is a cosmetic proxy; do not label it measured pressure.
- Closed valves and burst nodes are marked reachable before propagation stops. Define upstream/downstream ports and desired leak behavior explicitly. Alternate routes and multiple sources require tests.
- Source pumps lack powered/on state; goal tanks lack consumption; repair is not implemented. Reuse existing coolant solver rather than introduce a competing system.
- Validate valve RPC sender, range, line of sight and interaction authority. Use existing interaction contracts.
- Apply initial burst visuals on late join; unsubscribe named callbacks on despawn; handle manager lifetime and procedural topology changes.
- Avoid per-frame replication for every pipe; consider bounded simulation ticks, dirty state, quantization and client interpolation. Separate logical graph from individual visual meshes.
- Validate socket orientation, compatibility, deterministic topology, loops, disconnected networks, closed valves, burst/repair, multiple pumps, tanks, pressure gauges and multiplayer synchronization.
- Source logic preserved; inline comments condensed.
