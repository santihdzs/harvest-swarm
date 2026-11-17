// instanced wheat tufts that sway gently; colour runs from stem to golden ear
Shader "HarvestSwarm/Wheat"
{
    Properties
    {
        _Base ("Base", Color) = (0.80,0.62,0.30,1)
        _Tip ("Tip", Color) = (1.0,0.88,0.52,1)
        _Sway ("Sway", Float) = 0.06
        _Speed ("Speed", Float) = 1.4
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull Off
        CGPROGRAM
        #pragma surface surf SoftWrap vertex:vert
        #pragma target 3.0
        #pragma multi_compile_instancing
        #pragma instancing_options assumeuniformscaling
        fixed4 _Base, _Tip;
        float _Sway, _Speed;
        struct Input { float h; };

        half4 LightingSoftWrap(SurfaceOutput s, half3 lightDir, half atten)
        {
            // thin blades: light them softly and evenly instead of by their normals
            half4 c;
            c.rgb = s.Albedo * _LightColor0.rgb * 0.8 * lerp(0.7, 1.0, atten);
            c.a = 1;
            return c;
        }

        void vert(inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            float3 wp = mul(unity_ObjectToWorld, float4(0,0,0,1)).xyz;
            float h = saturate(v.vertex.y / 0.5);
            float phase = wp.x * 0.37 + wp.z * 0.23;
            float s = sin(_Time.y * _Speed + phase) + 0.4 * sin(_Time.y * _Speed * 2.3 + phase * 1.7);
            v.vertex.xz += float2(s, s * 0.5) * _Sway * h * h;
            o.h = h;
        }

        void surf(Input IN, inout SurfaceOutput o)
        {
            o.Albedo = lerp(_Base.rgb, _Tip.rgb, IN.h);
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
