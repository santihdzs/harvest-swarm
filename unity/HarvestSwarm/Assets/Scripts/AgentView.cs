// one machine. built from rounded primitives, it interpolates between telemetry
// frames (positions and headings never jump) and shows its state: dust while
// cutting, a grain stream while unloading, grain level in the tank or hopper,
// headlights at night, and a stale badge when frames stop arriving.
using UnityEngine;

namespace HarvestSwarm
{
    public class AgentView : MonoBehaviour
    {
        public AgentDto Data;
        public string Id;
        public bool Harvester;
        public FieldView Field;

        Vector3 from, to;
        float tFrom, tTo;
        float yaw, yawTarget;
        Transform body, grain, auger, header;
        Transform[] wheels;
        ParticleSystem dust, stream;
        Light[] lights;
        float visible = 1f, visibleTarget = 1f;
        Vector3 lastPos;
        public float LastFrameTime;

        public static AgentView Create(Transform parent, FieldView field, AgentMeta meta)
        {
            var go = new GameObject(meta.id);
            go.transform.SetParent(parent, false);
            var v = go.AddComponent<AgentView>();
            v.Id = meta.id;
            v.Field = field;
            v.Harvester = meta.cls == "CombineHarvester";
            v.BuildModel();
            var col = go.AddComponent<BoxCollider>();
            col.size = new Vector3(1.0f, 0.8f, 1.1f);
            col.center = new Vector3(0, 0.4f, 0);
            return v;
        }

        void BuildModel()
        {
            body = new GameObject("body").transform;
            body.SetParent(transform, false);
            var dark = Palette.Ink;
            if (Harvester)
            {
                MeshKit.Rounded(body, new Vector3(0, 0.34f, -0.05f), new Vector3(0.5f, 0.38f, 0.66f), Palette.Lime, 0.3f);
                MeshKit.Rounded(body, new Vector3(0, 0.62f, 0.12f), new Vector3(0.34f, 0.24f, 0.26f), Palette.Paper, 0.35f);
                MeshKit.Rounded(body, new Vector3(0, 0.63f, 0.25f), new Vector3(0.3f, 0.16f, 0.02f), Palette.Blue, 0.4f);
                var tank = MeshKit.Rounded(body, new Vector3(0, 0.6f, -0.2f), new Vector3(0.42f, 0.18f, 0.32f), Palette.Yellow, 0.3f).transform;
                grain = MeshKit.Rounded(tank, new Vector3(0, 0.55f, 0), new Vector3(0.85f, 0.5f, 0.85f), Palette.Hex("f5c95a"), 0.4f).transform;
                header = MeshKit.Rounded(body, new Vector3(0, 0.12f, 0.46f), new Vector3(0.98f, 0.12f, 0.16f), Palette.Yellow, 0.3f).transform;
                MeshKit.Part(header, PrimitiveType.Cylinder, new Vector3(0, 1.1f, 0.2f), new Vector3(0.18f, 0.48f, 0.18f), Palette.Lilac, new Vector3(0, 0, 90));
                var augerPivot = new GameObject("auger").transform;
                augerPivot.SetParent(body, false);
                augerPivot.localPosition = new Vector3(-0.22f, 0.62f, -0.15f);
                MeshKit.Part(augerPivot, PrimitiveType.Cylinder, new Vector3(-0.28f, 0, 0), new Vector3(0.05f, 0.28f, 0.05f), Palette.Lime, new Vector3(0, 0, 90));
                auger = augerPivot;
                wheels = new[]
                {
                    Wheel(new Vector3(-0.27f, 0.17f, 0.12f), 0.34f), Wheel(new Vector3(0.27f, 0.17f, 0.12f), 0.34f),
                    Wheel(new Vector3(-0.24f, 0.12f, -0.3f), 0.24f), Wheel(new Vector3(0.24f, 0.12f, -0.3f), 0.24f)
                };
            }
            else
            {
                MeshKit.Rounded(body, new Vector3(0, 0.3f, 0.26f), new Vector3(0.32f, 0.26f, 0.42f), Palette.Teal, 0.35f);
                MeshKit.Rounded(body, new Vector3(0, 0.55f, 0.18f), new Vector3(0.28f, 0.22f, 0.24f), Palette.Paper, 0.35f);
                MeshKit.Rounded(body, new Vector3(0, 0.56f, 0.3f), new Vector3(0.24f, 0.14f, 0.02f), Palette.Blue, 0.4f);
                var hopper = MeshKit.Rounded(body, new Vector3(0, 0.36f, -0.3f), new Vector3(0.46f, 0.34f, 0.46f), Palette.Coral, 0.3f).transform;
                grain = MeshKit.Rounded(hopper, new Vector3(0, 0.55f, 0), new Vector3(0.88f, 0.4f, 0.88f), Palette.Hex("f5c95a"), 0.4f).transform;
                MeshKit.Part(body, PrimitiveType.Cylinder, new Vector3(0, 0.15f, -0.02f), new Vector3(0.04f, 0.1f, 0.04f), dark, new Vector3(90, 0, 0));
                wheels = new[]
                {
                    Wheel(new Vector3(-0.19f, 0.15f, 0.12f), 0.3f), Wheel(new Vector3(0.19f, 0.15f, 0.12f), 0.3f),
                    Wheel(new Vector3(-0.15f, 0.1f, 0.4f), 0.2f), Wheel(new Vector3(0.15f, 0.1f, 0.4f), 0.2f),
                    Wheel(new Vector3(-0.27f, 0.15f, -0.3f), 0.3f), Wheel(new Vector3(0.27f, 0.15f, -0.3f), 0.3f)
                };
            }
            dust = Particles(new Color(0.88f, 0.8f, 0.62f, 0.55f), 0.18f, 14f);
            dust.transform.localPosition = new Vector3(0, 0.25f, -0.45f);
            stream = Particles(Palette.Hex("f5c95a"), 0.06f, 70f);
            stream.transform.localPosition = new Vector3(-0.55f, 0.62f, -0.15f);
            var shape = stream.shape; shape.angle = 4f;
            var main = stream.main; main.startSpeed = 1.6f; main.gravityModifier = 0.6f; main.startLifetime = 0.45f;
            stream.transform.localEulerAngles = new Vector3(10, -90, 0);
            lights = new Light[2];
            for (int k = 0; k < 2; k++)
            {
                var lg = new GameObject("headlight").AddComponent<Light>();
                lg.transform.SetParent(body, false);
                lg.transform.localPosition = new Vector3(k == 0 ? -0.12f : 0.12f, 0.45f, 0.5f);
                lg.transform.localEulerAngles = new Vector3(20, 0, 0);
                lg.type = LightType.Spot;
                lg.spotAngle = 60;
                lg.range = 4f;
                lg.intensity = 2.2f;
                lg.color = Palette.Hex("fff2c6");
                lg.enabled = false;
                lights[k] = lg;
            }
        }

        Transform Wheel(Vector3 pos, float d)
        {
            return MeshKit.Part(body, PrimitiveType.Cylinder, pos, new Vector3(d, 0.05f, d), Palette.Ink, new Vector3(0, 0, 90)).transform;
        }

        ParticleSystem Particles(Color c, float size, float rate)
        {
            var go = new GameObject("fx");
            go.transform.SetParent(body, false);
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main;
            main.startColor = c;
            main.startSize = size;
            main.startLifetime = 1.2f;
            main.startSpeed = 0.3f;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 300;
            var em = ps.emission; em.rateOverTime = rate;
            var shape = ps.shape; shape.shapeType = ParticleSystemShapeType.Cone; shape.angle = 25; shape.radius = 0.05f;
            var col = ps.colorOverLifetime; col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(c, 0), new GradientColorKey(c, 1) },
                      new[] { new GradientAlphaKey(c.a, 0), new GradientAlphaKey(0, 1) });
            col.color = g;
            var sz = ps.sizeOverLifetime; sz.enabled = true; sz.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0, 0.6f, 1, 1.6f));
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = Mats.New("Particle");
            return ps;
        }

        // road trip state for carts while they are off the grid
        string lastPhase = "";
        int phaseTick;
        const float RoadSpeed = 25f / 3.6f;   // m/s, mirrors machines.cart.road_speed_kmh

        float RoadFrac(AgentDto d, int tick)
        {
            if (d.phase != lastPhase) { lastPhase = d.phase; phaseTick = tick; }
            var h = Field.Header;
            float travelled = (tick - phaseTick) * h.dt_s * RoadSpeed / Mathf.Max(1f, h.road_m);
            switch (d.phase)
            {
                case "out": return Mathf.Clamp01(travelled);
                case "back": return 1f - Mathf.Clamp01(travelled);
                case "queue": case "unload": return 1f;
                default: return 0f;
            }
        }

        public void Push(AgentDto d, float now, float interval, int tick = 0)
        {
            Data = d;
            LastFrameTime = now;
            bool onRoad = !Harvester && !d.OnGrid && d.state != "DONE" && !string.IsNullOrEmpty(d.phase);
            float frac = onRoad ? RoadFrac(d, tick) : 0f;
            Vector3 target = d.OnGrid ? Field.CellCenter(d.cell) : onRoad ? Field.RoadPoint(frac) : Field.GateWorld;
            visibleTarget = d.OnGrid || onRoad ? 1f : 0f;
            if (tTo == 0) { from = to = target; transform.position = target; }
            from = transform.position;
            to = target;
            tFrom = now;
            tTo = now + Mathf.Max(0.02f, interval);
            int[] yaws = { 90, 180, 270, 0 };
            yawTarget = yaws[Mathf.Clamp(d.heading, 0, 3)];
            if (onRoad)
            {
                var dir = d.phase == "back" || d.phase == "enter" ? -Field.RoadDir : Field.RoadDir;
                yawTarget = Mathf.Atan2(dir.x, dir.z) * Mathf.Rad2Deg;
            }
        }

        public void SetNight(bool night)
        {
            foreach (var l in lights) l.enabled = night && Data != null && Data.OnGrid;
        }

        void Update()
        {
            if (Data == null) return;
            float u = Mathf.Clamp01((Time.time - tFrom) / Mathf.Max(1e-3f, tTo - tFrom));
            u = u * u * (3 - 2 * u);
            transform.position = Vector3.Lerp(from, to, u);
            yaw = Mathf.LerpAngle(yaw, yawTarget, 1 - Mathf.Exp(-10f * Time.deltaTime));
            transform.rotation = Quaternion.Euler(0, yaw, 0);
            visible = Mathf.MoveTowards(visible, visibleTarget, Time.deltaTime * 2.5f);
            // machines are drawn 1.35x their footprint so they read at field scale
            transform.localScale = Vector3.one * 1.45f * Mathf.SmoothStep(0, 1, visible);

            float moved = (transform.position - lastPos).magnitude;
            lastPos = transform.position;
            foreach (var w in wheels) w.Rotate(Vector3.up, moved * 360f, Space.Self);

            float fill = Data.cap > 0 ? Mathf.Clamp01(Data.load / Data.cap) : 0;
            grain.localScale = new Vector3(grain.localScale.x, Mathf.Lerp(0.02f, 0.5f, fill), grain.localScale.z);
            grain.localPosition = new Vector3(0, Mathf.Lerp(0.0f, 0.3f, fill), 0);
            grain.gameObject.SetActive(fill > 0.01f);

            bool cutting = Harvester && Data.state == "HARVESTING";
            Toggle(dust, cutting && Data.OnGrid);
            bool unloading = Harvester && !string.IsNullOrEmpty(Data.server) && Data.load > 1f && IsAdjacentServer();
            bool dumping = !Harvester && Data.phase == "unload" && Data.load > 1f;
            if (dumping)
            {
                // cart auger into the silo pit
                stream.transform.position = transform.position + Vector3.up * 0.9f;
                var dir = Field.SiloTop - stream.transform.position;
                stream.transform.rotation = Quaternion.LookRotation(dir.normalized);
            }
            Toggle(stream, unloading || dumping);
            if (auger != null)
            {
                float target = unloading ? 0f : 70f;
                auger.localRotation = Quaternion.Slerp(auger.localRotation, Quaternion.Euler(0, target, 0), Time.deltaTime * 4f);
            }
            if (header != null) header.localScale = new Vector3(Data.state == "HARVESTING" ? 0.98f : 0.9f, 0.12f, 0.16f);
        }

        bool IsAdjacentServer()
        {
            var other = World.Instance != null ? World.Instance.Find(Field, Data.server) : null;
            if (other == null || other.Data == null || !other.Data.OnGrid) return false;
            int dr = Mathf.Abs(other.Data.row - Data.row), dc = Mathf.Abs(other.Data.col - Data.col);
            if (dr + dc != 1) return false;
            // aim the stream at the cart
            var dir = other.transform.position - stream.transform.position;
            dir.y = 0;
            if (dir.sqrMagnitude > 1e-4f) stream.transform.rotation = Quaternion.LookRotation(dir.normalized + Vector3.up * 0.15f);
            return true;
        }

        static void Toggle(ParticleSystem ps, bool on)
        {
            if (on && !ps.isEmitting) ps.Play();
            else if (!on && ps.isEmitting) ps.Stop(true, ParticleSystemStopBehavior.StopEmitting);
        }
    }
}
