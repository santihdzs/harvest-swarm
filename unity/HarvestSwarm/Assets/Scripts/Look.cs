// palette and procedural meshes. colours are the loom palette used by the paper
// and slides (accent bc80bd, ink 323034), so figures and the ui read as one system.
using System.Collections.Generic;
using UnityEngine;

namespace HarvestSwarm
{
    public static class Palette
    {
        public static Color Hex(string h) { ColorUtility.TryParseHtmlString("#" + h, out var c); return c; }

        public static readonly Color Accent = Hex("bc80bd");
        public static readonly Color Coral = Hex("fb8072");
        public static readonly Color Lime = Hex("b3de69");
        public static readonly Color Orange = Hex("fdb462");
        public static readonly Color Pink = Hex("fccde5");
        public static readonly Color Teal = Hex("8dd3c7");
        public static readonly Color Yellow = Hex("ffed6f");
        public static readonly Color Lilac = Hex("bebada");
        public static readonly Color Blue = Hex("80b1d3");
        public static readonly Color Mint = Hex("ccebc5");
        public static readonly Color Grey = Hex("d9d9d9");
        public static readonly Color Ink = Hex("323034");
        public static readonly Color Paper = Hex("fbf8f3");

        // cell kinds in python order: CROP, HARVESTED, OBSTACLE, GATE, BARE
        public static readonly Color[] Cell =
        {
            Hex("d6b25e"), Hex("efe0b4"), Hex("9fcf8f"), Hex("cbbba7"), Hex("c3a382")
        };
        public static readonly Color Trampled = Hex("b99a52");

        // J terms in python order: time, distance, collision, idle, fuel, soil, labour, crop
        public static readonly Color[] Terms = { Accent, Coral, Grey, Orange, Blue, Lilac, Teal, Lime };
        public static readonly string[] TermNames = { "time", "distance", "collision", "idle", "fuel", "soil", "labour", "crop" };

        public static Color Heat(int passes)
        {
            if (passes <= 1) return new Color(0, 0, 0, 0);
            if (passes == 2) return new Color(Orange.r, Orange.g, Orange.b, 0.85f);
            if (passes == 3) return new Color(Coral.r, Coral.g, Coral.b, 0.9f);
            return new Color(Accent.r * 0.8f, Accent.g * 0.6f, Accent.b * 0.9f, 0.95f);
        }
    }

    public static class Mats
    {
        static readonly Dictionary<Color, Material> cache = new Dictionary<Color, Material>();
        static Shader soft;

        public static Material Soft(Color c, float rim = 0.22f)
        {
            if (cache.TryGetValue(c, out var m)) return m;
            if (soft == null) soft = Resources.Load<Shader>("Shaders/Soft");
            m = new Material(soft) { color = c, enableInstancing = true };
            m.SetFloat("_Rim", rim);
            cache[c] = m;
            return m;
        }

        public static Material New(string shader) => new Material(Resources.Load<Shader>("Shaders/" + shader));
    }

    public static class MeshKit
    {
        static readonly Dictionary<string, Mesh> cache = new Dictionary<string, Mesh>();

        // rounded box: a subdivided cube whose points are pushed onto an inner box
        // plus radius, which gives smooth rounded edges with correct normals
        public static Mesh RoundedBox(float r = 0.25f, int seg = 6)
        {
            string key = "rb" + r + seg;
            if (cache.TryGetValue(key, out var m)) return m;
            var verts = new List<Vector3>();
            var norms = new List<Vector3>();
            var tris = new List<int>();
            Vector3 inner = Vector3.one * (0.5f - r);
            Vector3[] dirs = { Vector3.up, Vector3.down, Vector3.left, Vector3.right, Vector3.forward, Vector3.back };
            foreach (var n in dirs)
            {
                Vector3 a = new Vector3(n.y, n.z, n.x), b = Vector3.Cross(n, a);
                int start = verts.Count;
                for (int i = 0; i <= seg; i++)
                for (int j = 0; j <= seg; j++)
                {
                    Vector3 p = n * 0.5f + a * (i / (float)seg - 0.5f) + b * (j / (float)seg - 0.5f);
                    Vector3 c = Vector3.Max(-inner, Vector3.Min(inner, p));
                    Vector3 d = (p - c).normalized;
                    verts.Add(c + d * r);
                    norms.Add(d);
                }
                for (int i = 0; i < seg; i++)
                for (int j = 0; j < seg; j++)
                {
                    int v0 = start + i * (seg + 1) + j;
                    int v1 = v0 + 1, v2 = v0 + seg + 1, v3 = v2 + 1;
                    tris.AddRange(new[] { v0, v1, v2, v1, v3, v2 });
                }
            }
            m = new Mesh();
            m.SetVertices(verts);
            m.SetNormals(norms);
            m.SetTriangles(tris, 0);
            // make winding outward regardless of the basis handedness per face
            var t = m.triangles;
            for (int i = 0; i < t.Length; i += 3)
            {
                Vector3 p0 = verts[t[i]], p1 = verts[t[i + 1]], p2 = verts[t[i + 2]];
                if (Vector3.Dot(Vector3.Cross(p1 - p0, p2 - p0), norms[t[i]]) < 0) { (t[i + 1], t[i + 2]) = (t[i + 2], t[i + 1]); }
            }
            m.triangles = t;
            m.RecalculateBounds();
            cache[key] = m;
            return m;
        }

        // a wheat tuft: a few tapered blades with ears, about half a unit tall
        public static Mesh Tuft()
        {
            if (cache.TryGetValue("tuft", out var m)) return m;
            var v = new List<Vector3>();
            var t = new List<int>();
            var rnd = new System.Random(7);
            for (int k = 0; k < 7; k++)
            {
                float ang = k / 7f * Mathf.PI * 2 + (float)rnd.NextDouble() * 0.5f;
                float rad = 0.04f + (float)rnd.NextDouble() * 0.08f;
                float h = 0.38f + (float)rnd.NextDouble() * 0.14f;
                Vector3 basePos = new Vector3(Mathf.Cos(ang) * rad, 0, Mathf.Sin(ang) * rad);
                Vector3 lean = new Vector3(Mathf.Cos(ang), 0, Mathf.Sin(ang)) * 0.05f;
                float w = 0.025f;
                // four-sided pointed blade
                int s = v.Count;
                v.Add(basePos + new Vector3(-w, 0, 0)); v.Add(basePos + new Vector3(w, 0, 0));
                v.Add(basePos + new Vector3(0, 0, -w)); v.Add(basePos + new Vector3(0, 0, w));
                v.Add(basePos + lean + Vector3.up * h);
                t.AddRange(new[] { s, s + 4, s + 1, s + 1, s + 4, s, s + 2, s + 4, s + 3, s + 3, s + 4, s + 2 });
                // ear: a stretched octahedron near the tip
                Vector3 e = basePos + lean * 0.9f + Vector3.up * (h - 0.05f);
                int q = v.Count;
                float ew = 0.03f, eh = 0.07f;
                v.Add(e + Vector3.up * eh); v.Add(e - Vector3.up * eh);
                v.Add(e + Vector3.right * ew); v.Add(e - Vector3.right * ew);
                v.Add(e + Vector3.forward * ew); v.Add(e - Vector3.forward * ew);
                int[] ring = { q + 2, q + 4, q + 3, q + 5 };
                for (int i = 0; i < 4; i++)
                {
                    int a = ring[i], b = ring[(i + 1) % 4];
                    t.AddRange(new[] { q, b, a, q + 1, a, b });
                }
            }
            m = new Mesh();
            m.SetVertices(v);
            m.SetTriangles(t, 0);
            m.RecalculateNormals();
            m.RecalculateBounds();
            cache["tuft"] = m;
            return m;
        }

        public static GameObject Part(Transform parent, PrimitiveType type, Vector3 pos, Vector3 scale, Color c, Vector3 euler = default)
        {
            var go = GameObject.CreatePrimitive(type);
            Object.Destroy(go.GetComponent<Collider>());
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localScale = scale;
            go.transform.localEulerAngles = euler;
            go.GetComponent<MeshRenderer>().sharedMaterial = Mats.Soft(c);
            return go;
        }

        public static GameObject Rounded(Transform parent, Vector3 pos, Vector3 scale, Color c, float r = 0.25f)
        {
            var go = new GameObject("rounded");
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localScale = scale;
            go.AddComponent<MeshFilter>().sharedMesh = RoundedBox(r);
            go.AddComponent<MeshRenderer>().sharedMaterial = Mats.Soft(c);
            return go;
        }
    }
}
