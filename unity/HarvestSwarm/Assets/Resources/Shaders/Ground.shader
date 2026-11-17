// field ground: one texel per cell, toggleable grid lines and compaction heatmap
Shader "HarvestSwarm/Ground"
{
    Properties
    {
        _MainTex ("Cells", 2D) = "white" {}
        _HeatTex ("Heat", 2D) = "black" {}
        _Cells ("Cols, Rows", Vector) = (10,10,0,0)
        _Grid ("Grid", Range(0,1)) = 1
        _GridColor ("Grid Color", Color) = (0.2,0.19,0.2,0.18)
        _Heat ("Heat", Range(0,1)) = 0
        _Wrap ("Wrap", Range(0,1)) = 0.6
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf SoftWrap fullforwardshadows
        #pragma target 3.0
        sampler2D _MainTex, _HeatTex;
        float4 _Cells;
        half _Grid, _Heat, _Wrap;
        fixed4 _GridColor;
        struct Input { float2 uv_MainTex; };

        half4 LightingSoftWrap(SurfaceOutput s, half3 lightDir, half atten)
        {
            half diff = saturate((dot(s.Normal, lightDir) + _Wrap) / (1 + _Wrap));
            half4 c;
            c.rgb = s.Albedo * _LightColor0.rgb * diff * lerp(0.6, 1.0, atten);
            c.a = 1;
            return c;
        }

        void surf(Input IN, inout SurfaceOutput o)
        {
            float2 uv = IN.uv_MainTex;
            fixed3 col = tex2D(_MainTex, uv).rgb;
            fixed4 heat = tex2D(_HeatTex, uv);
            col = lerp(col, heat.rgb, heat.a * _Heat);
            float2 g = frac(uv * _Cells.xy);
            float2 d = min(g, 1 - g) / fwidth(uv * _Cells.xy);
            float gl = 1 - saturate(min(d.x, d.y) - 0.5);
            col = lerp(col, _GridColor.rgb, gl * _GridColor.a * _Grid);
            o.Albedo = col;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
