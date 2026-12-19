# URP sight-glass liquid and modular pipe sockets
Owner-supplied experimental reference; not compiled or tested.

## PipeLiquidURP.shader
```hlsl
Shader "Custom/PipeLiquidURP"
{
    Properties
    {
        _BaseColor ("Liquid Base Color", Color) = (0.05, 0.45, 0.25, 0.9)
        _GlowColor ("Bubble / Vein Highlight", Color) = (0.2, 0.95, 0.5, 1.0)
        _NoiseTex ("Flow Noise Texture", 2D) = "white" {}
        _FillAmount ("Fill Amount", Range(0.0, 1.0)) = 0.0
        _FlowSpeed ("Flow Speed", Float) = 1.8
        _MeniscusWidth ("Leading Edge Glow Width", Range(0.01, 0.2)) = 0.06
    }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "Queue"="Transparent" "RenderType"="Transparent" }
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            struct Attributes
            {
                float4 positionOS : POSITION;
                float2 uv : TEXCOORD0;
            };
            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                float2 uv : TEXCOORD0;
            };
            TEXTURE2D(_NoiseTex);
            SAMPLER(sampler_NoiseTex);
            CBUFFER_START(UnityPerMaterial)
                half4 _BaseColor;
                half4 _GlowColor;
                float4 _NoiseTex_ST;
                float _FillAmount;
                float _FlowSpeed;
                float _MeniscusWidth;
            CBUFFER_END
            Varyings vert(Attributes IN)
            {
                Varyings OUT;
                OUT.positionHCS = TransformObjectToHClip(IN.positionOS.xyz);
                OUT.uv = IN.uv;
                return OUT;
            }
            half4 frag(Varyings IN) : SV_Target
            {
                float edgeDist = _FillAmount - IN.uv.y;
                clip(edgeDist);
                float2 uv1 = IN.uv * _NoiseTex_ST.xy - float2(0, _Time.y * _FlowSpeed);
                float2 uv2 = IN.uv * (_NoiseTex_ST.xy * 1.7) - float2(0.2, _Time.y * (_FlowSpeed * 1.35));
                float n1 = SAMPLE_TEXTURE2D(_NoiseTex, sampler_NoiseTex, uv1).r;
                float n2 = SAMPLE_TEXTURE2D(_NoiseTex, sampler_NoiseTex, uv2).r;
                float swirl = n1 * n2;
                float leadingFront = 1.0 - smoothstep(0.0, _MeniscusWidth, edgeDist);
                half3 col = lerp(_BaseColor.rgb, _GlowColor.rgb, saturate(swirl * 1.6 + leadingFront));
                return half4(col, _BaseColor.a);
            }
            ENDHLSL
        }
    }
}
```

## PipeAutoConnector.cs
```csharp
using System.Collections.Generic;
using UnityEngine;

[ExecuteAlways]
[RequireComponent(typeof(PipeNode))]
public class PipeAutoConnector : MonoBehaviour
{
    [Header("Flange Sockets")]
    public Transform[] pipeSockets;
    public float connectionTolerance = 0.15f;
    private PipeNode _pipeNode;

    void OnEnable()
    {
        _pipeNode = GetComponent<PipeNode>();
        RebuildAllPipeConnections();
    }

    [ContextMenu("Rebuild All Pipe Connections")]
    public void RebuildAllPipeConnections()
    {
        PipeAutoConnector[] allConnectors = FindObjectsByType<PipeAutoConnector>(FindObjectsSortMode.None);
        if (PipeNetworkManager.Instance != null)
            PipeNetworkManager.Instance.allPipes.Clear();

        foreach (var connector in allConnectors)
        {
            if (connector._pipeNode == null)
                connector._pipeNode = connector.GetComponent<PipeNode>();
            connector._pipeNode.connectedNeighbors.Clear();
            if (PipeNetworkManager.Instance != null)
                PipeNetworkManager.Instance.allPipes.Add(connector._pipeNode);
        }

        for (int i = 0; i < allConnectors.Length; i++)
        {
            for (int j = i + 1; j < allConnectors.Length; j++)
            {
                if (ArePipesTouching(allConnectors[i], allConnectors[j]))
                {
                    allConnectors[i]._pipeNode.connectedNeighbors.Add(allConnectors[j]._pipeNode);
                    allConnectors[j]._pipeNode.connectedNeighbors.Add(allConnectors[i]._pipeNode);
                }
            }
        }
    }

    bool ArePipesTouching(PipeAutoConnector a, PipeAutoConnector b)
    {
        if (a.pipeSockets == null || b.pipeSockets == null) return false;
        foreach (Transform sockA in a.pipeSockets)
        {
            if (sockA == null) continue;
            foreach (Transform sockB in b.pipeSockets)
            {
                if (sockB == null) continue;
                if (Vector3.Distance(sockA.position, sockB.position) <= connectionTolerance)
                    return true;
            }
        }
        return false;
    }

    void OnDrawGizmosSelected()
    {
        if (pipeSockets == null) return;
        foreach (Transform sock in pipeSockets)
        {
            if (sock == null) continue;
            Gizmos.color = (_pipeNode != null && _pipeNode.connectedNeighbors.Count > 0) ? Color.green : Color.yellow;
            Gizmos.DrawWireSphere(sock.position, connectionTolerance);
        }
    }
}
```

## Owner workflow
- Inner cylinder UV.y runs inlet 0 to outlet 1; PipeNode MaterialPropertyBlock drives _FillAmount.
- Dark crimson/arterial red for biological pipes; sludge green/toxic lime for coolant.
- Socket_In, Socket_Out, Socket_Branch at open flanges; Unity V vertex snapping; context menu rebuild; socket gizmos.
- GoalTank nextFill >= .99 candidate reward trigger for bulkhead, extraction elevator or containment chamber.

## Review notes (not tested)
- OnEnable does not rebuild on every transform move; use explicit editor rebuild or debounced change tracking with Undo and scene dirty handling. Avoid prefab-stage/cross-scene mutation and client-side topology changes.
- Pairwise matching is quadratic; use spatial hashing for large procedural facilities. Check socket orientation, diameter/type, network identity, symmetric tolerance and one-to-one port occupancy. Current gizmos indicate node connectivity, not per-socket connectivity, and use yellow rather than red.
- Recalculate existing authoritative flow solver after topology changes; avoid clearing unrelated manager registrations. Coordinate with existing coolant and modular infrastructure contracts.
- Shader is unlit transparent visualization, not physical fluid. Test zero/full fill, UV orientation, reverse flow, curved pipes, transparency sorting and overdraw; noise texture offset is unused. Bright color alone does not guarantee bloom. Test actual Unity 6 URP.
- Goal completion should be server-authoritative, idempotent and based on validated mission conditions rather than cosmetic fill alone.
- Source logic preserved, inline comments condensed.
