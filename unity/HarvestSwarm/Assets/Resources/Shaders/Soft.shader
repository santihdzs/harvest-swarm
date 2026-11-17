// soft wrap lighting with a rim, the rounded pastel look used for every prop
Shader "HarvestSwarm/Soft"
{
    Properties
    {
        _Color ("Color", Color) = (1,1,1,1)
        _Wrap ("Wrap", Range(0,1)) = 0.5
        _Rim ("Rim", Range(0,1)) = 0.25
        _Emission ("Emission", Color) = (0,0,0,0)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf SoftWrap fullforwardshadows addshadow
        #pragma target 3.0
        #pragma multi_compile_instancing
        fixed4 _Color;
        half _Wrap, _Rim;
        fixed4 _Emission;
        struct Input { float3 viewDir; };

        half4 LightingSoftWrap(SurfaceOutput s, half3 lightDir, half atten)
        {
            half ndl = dot(s.Normal, lightDir);
            half diff = saturate((ndl + _Wrap) / (1 + _Wrap));
            half sh = lerp(0.55, 1.0, atten);
            half4 c;
            c.rgb = s.Albedo * _LightColor0.rgb * diff * sh;
            c.a = s.Alpha;
            return c;
        }

        void surf(Input IN, inout SurfaceOutput o)
        {
            o.Albedo = _Color.rgb;
            half rim = pow(1 - saturate(dot(normalize(IN.viewDir), o.Normal)), 3);
            o.Emission = _Emission.rgb + _Color.rgb * rim * _Rim;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
