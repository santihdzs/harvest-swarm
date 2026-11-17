// renders one lane's field: a ground quad textured one texel per cell (grid and
// compaction heatmap live in the shader), instanced swaying wheat on standing
// crop, props on obstacles, the gate road and the silo.
using System.Collections.Generic;
using UnityEngine;

namespace HarvestSwarm
{
    public class FieldView : MonoBehaviour
    {
        public FieldHeader Header { get; private set; }
        public int Rows => Header.rows;
        public int Cols => Header.cols;
        public Vector3 Origin => transform.position;
        public int[] Kinds;
        public int[] Passes;

        Texture2D cellTex, heatTex;
        Material groundMat, wheatMat;
        Mesh tuft;
        List<Matrix4x4>[] cellTufts;
        Matrix4x4[] batch = new Matrix4x4[0];
        int batchCount;
        bool dirty = true;
        float growStart;
        bool texDirty;

        public Vector3 CellCenter(int cell)
        {
            int r = cell / Header.cols, c = cell % Header.cols;
            return Origin + new Vector3(c + 0.5f, 0, -(r + 0.5f));
        }

        public Vector3 GateWorld => CellCenter(Header.gate);
        public Vector3 RoadDir { get; private set; } = Vector3.left;
        public Vector3 SiloPad => GateWorld + RoadDir * 7.2f;
        public Vector3 SiloTop => GateWorld + RoadDir * 8.5f + Vector3.up * 2.4f;
        TextMesh siloLabel;

        // road drawn from the gate to the silo yard; frac 0 = gate, 1 = unloading pad
        public Vector3 RoadPoint(float frac) => Vector3.Lerp(GateWorld, SiloPad, Mathf.Clamp01(frac));

        public void SetDelivered(float tonnes)
        {
            if (siloLabel != null) siloLabel.text = $"silo  {tonnes:0.0} t";
        }

        public void Build(FieldHeader h)
        {
            Header = h;
            Kinds = (int[])h.kinds.Clone();
            Passes = new int[Kinds.Length];
            foreach (Transform ch in transform) Destroy(ch.gameObject);

            cellTex = new Texture2D(h.cols, h.rows, TextureFormat.RGBA32, false) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
            heatTex = new Texture2D(h.cols, h.rows, TextureFormat.RGBA32, false) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
            for (int i = 0; i < Kinds.Length; i++) { PaintCell(i, false); heatTex.SetPixel(i % h.cols, h.rows - 1 - i / h.cols, Color.clear); }
            cellTex.Apply();
            heatTex.Apply();

            var ground = new GameObject("ground");
            ground.transform.SetParent(transform, false);
            ground.transform.localPosition = new Vector3(h.cols / 2f, 0, -h.rows / 2f);
            ground.AddComponent<MeshFilter>().sharedMesh = Quad(h.cols, h.rows);
            groundMat = Mats.New("Ground");
            groundMat.SetTexture("_MainTex", cellTex);
            groundMat.SetTexture("_HeatTex", heatTex);
            groundMat.SetVector("_Cells", new Vector4(h.cols, h.rows, 0, 0));
            var mr = ground.AddComponent<MeshRenderer>();
            mr.sharedMaterial = groundMat;
            ground.AddComponent<BoxCollider>().size = new Vector3(h.cols, 0.01f, h.rows);

            // soft grass skirt around the field so the edge reads as a field, not a void
            var skirt = MeshKit.Rounded(transform, new Vector3(h.cols / 2f, -0.08f, -h.rows / 2f),
                                        new Vector3(h.cols + 16, 0.12f, h.rows + 16), Palette.Hex("bfe3a8"), 0.04f);
            skirt.name = "skirt";

            tuft = MeshKit.Tuft();
            wheatMat = Mats.New("Wheat");
            wheatMat.enableInstancing = true;
            cellTufts = new List<Matrix4x4>[Kinds.Length];
            var rng = new System.Random(h.rows * 7919 + h.cols);
            float mean = 0; int n = 0;
            for (int i = 0; i < Kinds.Length; i++) if (Kinds[i] == 0) { mean += h.yield_kg[i]; n++; }
            mean = n > 0 ? mean / n : 1;
            for (int i = 0; i < Kinds.Length; i++)
            {
                if (Kinds[i] == 0)
                {
                    var list = new List<Matrix4x4>(4);
                    float growth = Mathf.Clamp(h.yield_kg[i] / mean, 0.7f, 1.25f);
                    for (int k = 0; k < 4; k++)
                    {
                        var p = CellCenter(i) + new Vector3((k % 2 - 0.5f) * 0.5f + (float)(rng.NextDouble() - 0.5) * 0.18f, 0,
                                                            (k / 2 - 0.5f) * 0.5f + (float)(rng.NextDouble() - 0.5) * 0.18f);
                        var rot = Quaternion.Euler(0, (float)rng.NextDouble() * 360, 0);
                        list.Add(Matrix4x4.TRS(p, rot, Vector3.one * growth * (0.9f + (float)rng.NextDouble() * 0.2f)));
                    }
                    cellTufts[i] = list;
                }
                else if (Kinds[i] == 2) Obstacle(i, rng);
            }
            Silo(h);
            Scenery(h, rng);
            growStart = Time.time;
            dirty = true;
        }

        void PaintCell(int i, bool trampled)
        {
            var c = Palette.Cell[Mathf.Clamp(Kinds[i], 0, 4)];
            if (trampled && Kinds[i] == 0) c = Palette.Trampled;
            // gentle checker so individual cells read even without the grid
            int r = i / Header.cols, col = i % Header.cols;
            if (((r + col) & 1) == 0) c *= 0.975f;
            c.a = 1;
            cellTex.SetPixel(col, Header.rows - 1 - r, c);
            texDirty = true;
        }

        public void Apply(CellDto[] cells)
        {
            if (cells == null) return;
            foreach (var e in cells)
            {
                if (e.i < 0 || e.i >= Kinds.Length) continue;
                bool wasCrop = Kinds[e.i] == 0;
                Kinds[e.i] = e.k;
                Passes[e.i] = e.p;
                PaintCell(e.i, e.t);
                heatTex.SetPixel(e.i % Header.cols, Header.rows - 1 - e.i / Header.cols, Palette.Heat(e.p));
                if (wasCrop && e.k != 0) { cellTufts[e.i] = null; dirty = true; }
            }
        }

        public void SetGrid(bool on) { if (groundMat) groundMat.SetFloat("_Grid", on ? 1 : 0); }
        public void SetHeat(bool on) { if (groundMat) groundMat.SetFloat("_Heat", on ? 1 : 0); }

        void LateUpdate()
        {
            if (Header == null) return;
            if (texDirty) { cellTex.Apply(); heatTex.Apply(); texDirty = false; }
            float g = Mathf.SmoothStep(0, 1, (Time.time - growStart) / 1.8f);
            if (dirty || g < 1)
            {
                batchCount = 0;
                foreach (var l in cellTufts) if (l != null) batchCount += l.Count;
                if (batch.Length < batchCount) batch = new Matrix4x4[batchCount];
                int k = 0;
                foreach (var l in cellTufts)
                {
                    if (l == null) continue;
                    foreach (var m in l) batch[k++] = g < 1 ? m * Matrix4x4.Scale(new Vector3(1, g, 1)) : m;
                }
                dirty = false;
            }
            if (batchCount > 0)
            {
                var rp = new RenderParams(wheatMat)
                {
                    receiveShadows = true,
                    shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off,
                    worldBounds = new Bounds(Origin + new Vector3(Header.cols / 2f, 0.5f, -Header.rows / 2f), new Vector3(Header.cols + 2, 3, Header.rows + 2)),
                };
                Graphics.RenderMeshInstanced(rp, tuft, 0, batch, batchCount);
            }
        }

        void Obstacle(int i, System.Random rng)
        {
            var p = CellCenter(i) - Origin;
            int r = i / Header.cols, c = i % Header.cols;
            bool edge = r == 0 || c == 0 || r == Header.rows - 1 || c == Header.cols - 1;
            double roll = rng.NextDouble();
            var root = new GameObject("obstacle").transform;
            root.SetParent(transform, false);
            root.localPosition = p;
            if (roll < 0.55)
            {
                // round tree
                MeshKit.Part(root, PrimitiveType.Cylinder, new Vector3(0, 0.25f, 0), new Vector3(0.12f, 0.25f, 0.12f), Palette.Hex("a47c5b"));
                float s = 0.55f + (float)rng.NextDouble() * 0.25f;
                MeshKit.Part(root, PrimitiveType.Sphere, new Vector3(0, 0.7f, 0), Vector3.one * s, roll < 0.3 ? Palette.Lime : Palette.Teal);
                MeshKit.Part(root, PrimitiveType.Sphere, new Vector3(0.12f, 0.95f, 0.05f), Vector3.one * s * 0.6f, Palette.Mint);
            }
            else if (roll < 0.85 || edge)
            {
                MeshKit.Rounded(root, new Vector3(0, 0.14f, 0), new Vector3(0.6f, 0.3f, 0.5f), Palette.Hex("c7c2bb"), 0.45f)
                       .transform.localEulerAngles = new Vector3(0, (float)rng.NextDouble() * 90, 0);
            }
            else
            {
                MeshKit.Part(root, PrimitiveType.Cylinder, new Vector3(0, 0.02f, 0), new Vector3(0.9f, 0.02f, 0.9f), Palette.Blue);
            }
        }

        void Silo(FieldHeader h)
        {
            int gr = h.gate / h.cols, gc = h.gate % h.cols;
            Vector3 dir = gc == 0 ? Vector3.left : gc == h.cols - 1 ? Vector3.right : gr == 0 ? Vector3.forward : Vector3.back;
            RoadDir = dir;
            var gate = CellCenter(h.gate) - Origin;
            var road = MeshKit.Rounded(transform, gate + dir * 3.8f + Vector3.down * 0.03f, Vector3.one, Palette.Cell[3], 0.08f).transform;
            road.localScale = new Vector3(Mathf.Abs(dir.x) * 7.6f + Mathf.Abs(dir.z) * 1.1f, 0.06f, Mathf.Abs(dir.z) * 7.6f + Mathf.Abs(dir.x) * 1.1f);
            var pad = MeshKit.Rounded(transform, gate + dir * 7.4f + Vector3.down * 0.02f, new Vector3(2.4f, 0.07f, 2.4f), Palette.Hex("d8cbb8"), 0.1f);
            var site = new GameObject("silo").transform;
            site.SetParent(transform, false);
            site.localPosition = gate + dir * 8.5f;
            Vector3 side = Vector3.Cross(dir, Vector3.up);
            for (int k = 0; k < 3; k++)
            {
                var pos = side * (k - 1) * 1.4f;
                float hh = 2.2f + (k == 1 ? 0.6f : 0);
                MeshKit.Part(site, PrimitiveType.Cylinder, pos + Vector3.up * hh / 2, new Vector3(1.2f, hh / 2, 1.2f), k == 1 ? Palette.Grey : Palette.Paper);
                MeshKit.Part(site, PrimitiveType.Sphere, pos + Vector3.up * hh, new Vector3(1.22f, 0.7f, 1.22f), Palette.Accent);
            }
            // elevator leg and a small barn so the yard reads as a working silo
            MeshKit.Part(site, PrimitiveType.Cylinder, -dir * 0.9f + Vector3.up * 1.8f, new Vector3(0.18f, 1.8f, 0.18f), Palette.Grey);
            var barn = MeshKit.Rounded(site, side * 3.4f + Vector3.up * 0.55f, new Vector3(1.6f, 1.1f, 2.0f), Palette.Coral, 0.15f).transform;
            MeshKit.Rounded(barn, new Vector3(0, 0.62f, 0), new Vector3(1.08f, 0.35f, 1.05f), Palette.Paper, 0.3f);
            var label = new GameObject("silo label");
            label.transform.SetParent(site, false);
            label.transform.localPosition = Vector3.up * 3.8f;
            siloLabel = label.AddComponent<TextMesh>();
            var font = Resources.Load<Font>("Fonts/Nunito");
            siloLabel.font = font;
            label.GetComponent<MeshRenderer>().sharedMaterial = font.material;
            siloLabel.fontSize = 64;
            siloLabel.characterSize = 0.06f;
            siloLabel.anchor = TextAnchor.MiddleCenter;
            siloLabel.color = Palette.Ink;
            siloLabel.text = "silo  0.0 t";
        }

        void Scenery(FieldHeader h, System.Random rng)
        {
            // a loose ring of trees and hay bales outside the field, never on the road
            var root = new GameObject("scenery").transform;
            root.SetParent(transform, false);
            int n = (h.rows + h.cols) / 2;
            for (int k = 0; k < n; k++)
            {
                float t = (float)rng.NextDouble();
                int side = rng.Next(4);
                float off = 2.5f + (float)rng.NextDouble() * 4.5f;
                Vector3 p = side switch
                {
                    0 => new Vector3(t * h.cols, 0, off),
                    1 => new Vector3(t * h.cols, 0, -h.rows - off),
                    2 => new Vector3(-off, 0, -t * h.rows),
                    _ => new Vector3(h.cols + off, 0, -t * h.rows),
                };
                var g = CellCenter(h.gate) - Origin;
                var toGate = p - g;
                if (Vector3.Dot(toGate, RoadDir) > 0 && Vector3.Cross(toGate.normalized, RoadDir).magnitude < 0.5f && toGate.magnitude < 14f) continue;
                var tr = new GameObject("tree").transform;
                tr.SetParent(root, false);
                tr.localPosition = p;
                if (rng.NextDouble() < 0.75)
                {
                    float s = 0.8f + (float)rng.NextDouble() * 0.6f;
                    MeshKit.Part(tr, PrimitiveType.Cylinder, new Vector3(0, 0.35f * s, 0), new Vector3(0.18f, 0.35f, 0.18f) * s, Palette.Hex("a47c5b"));
                    MeshKit.Part(tr, PrimitiveType.Sphere, new Vector3(0, 1.0f * s, 0), Vector3.one * 0.9f * s, rng.NextDouble() < 0.5 ? Palette.Lime : Palette.Teal);
                }
                else
                {
                    MeshKit.Part(tr, PrimitiveType.Cylinder, new Vector3(0, 0.25f, 0), new Vector3(0.5f, 0.25f, 0.5f), Palette.Hex("f2d47a"), new Vector3(90, (float)rng.NextDouble() * 180, 0));
                }
            }
        }

        static Mesh Quad(int w, int hgt)
        {
            var m = new Mesh();
            m.vertices = new[] { new Vector3(-w / 2f, 0, -hgt / 2f), new Vector3(w / 2f, 0, -hgt / 2f), new Vector3(-w / 2f, 0, hgt / 2f), new Vector3(w / 2f, 0, hgt / 2f) };
            m.uv = new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(0, 1), new Vector2(1, 1) };
            m.triangles = new[] { 0, 2, 1, 1, 2, 3 };
            m.normals = new[] { Vector3.up, Vector3.up, Vector3.up, Vector3.up };
            m.RecalculateBounds();
            return m;
        }
    }
}
