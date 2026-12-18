// Minimal built-in-pipeline shader for the ProcGen placeholder geometry. Lives in a Resources folder so it is always
// included in player builds (Shader.Find on Standard returned null / rendered magenta in the Linux CI player).
Shader "ContainmentShift/ProcGenFlat"
{
    Properties { _Color ("Color", Color) = (1,1,1,1) }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            fixed4 _Color;
            struct v2f { float4 pos : SV_POSITION; float3 n : TEXCOORD0; };
            v2f vert(appdata_base v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.n = UnityObjectToWorldNormal(v.normal);
                return o;
            }
            fixed4 frag(v2f i) : SV_Target
            {
                float l = saturate(dot(normalize(i.n), normalize(float3(0.4, 0.8, 0.3)))) * 0.6 + 0.4;
                return fixed4(_Color.rgb * l, 1);
            }
            ENDCG
        }
    }
    Fallback Off
}
