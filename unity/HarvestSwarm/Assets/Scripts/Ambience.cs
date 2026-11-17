// day/night tied to the sim clock (night shift is a cost term in J, so it is
// shown, not decorative), high drifting clouds on their own layer, and the odd
// flock of birds.
using System.Collections.Generic;
using UnityEngine;

namespace HarvestSwarm
{
    public class Ambience : MonoBehaviour
    {
        public Color SkyColor = Palette.Hex("cfe8f3");
        public float Hour = 8f;
        public bool Night;
        Light sun;
        readonly List<Transform> clouds = new List<Transform>();
        Transform flock;
        readonly List<Transform> wings = new List<Transform>();
        float nextFlock = 8f;
        Vector3 flockVel;

        static readonly Color DaySky = Palette.Hex("cfe8f3");
        static readonly Color DuskSky = Palette.Hex("f7d6c9");
        static readonly Color NightSky = Palette.Hex("2f3350");

        void Awake()
        {
            sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = 0.55f;
            sun.transform.SetParent(transform, false);
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            var rng = new System.Random(3);
            for (int i = 0; i < 9; i++)
            {
                var c = new GameObject("cloud").transform;
                c.SetParent(transform, false);
                c.position = new Vector3((float)rng.NextDouble() * 260 - 60, 70 + (float)rng.NextDouble() * 25, -(float)rng.NextDouble() * 160 + 40);
                int puffs = 3 + rng.Next(3);
                for (int k = 0; k < puffs; k++)
                {
                    var p = MeshKit.Part(c, PrimitiveType.Sphere, new Vector3(k * 3.2f - puffs * 1.6f, (float)rng.NextDouble(), (float)rng.NextDouble() * 2),
                                         new Vector3(6, 3.2f, 5) * (0.7f + (float)rng.NextDouble() * 0.5f), Color.white);
                    p.layer = CameraRig.CloudLayer;
                    var r = p.GetComponent<MeshRenderer>();
                    r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    r.receiveShadows = false;
                }
                clouds.Add(c);
            }
            flock = new GameObject("flock").transform;
            flock.SetParent(transform, false);
            for (int i = 0; i < 5; i++)
            {
                var b = new GameObject("bird").transform;
                b.SetParent(flock, false);
                b.localPosition = new Vector3(-Mathf.Abs(i - 2) * 1.2f, 0, (i - 2) * 1.1f);
                for (int s = -1; s <= 1; s += 2)
                {
                    var w = MeshKit.Rounded(b, new Vector3(0, 0, s * 0.3f), new Vector3(0.3f, 0.04f, 0.6f), Palette.Ink, 0.4f).transform;
                    w.gameObject.layer = CameraRig.CloudLayer;      // scenery: hidden in reading views
                    wings.Add(w);
                }
            }
            flock.gameObject.SetActive(false);
            SetHour(8f);
        }

        public void SetHour(float hour)
        {
            Hour = hour;
            // sun elevation follows a day arc from 06:00 to 20:00
            float dayPos = Mathf.InverseLerp(6f, 20f, hour);
            float elev = Mathf.Sin(dayPos * Mathf.PI);
            bool day = hour >= 6f && hour < 20f;
            Night = !day;
            float dusk = day ? Mathf.Clamp01(1 - elev * 2.2f) : 0;
            Color sky = day ? Color.Lerp(DaySky, DuskSky, dusk) : NightSky;
            SkyColor = sky;
            sun.transform.rotation = Quaternion.Euler(day ? Mathf.Lerp(12, 62, elev) : 40, Mathf.Lerp(-60, 240, dayPos), 0);
            sun.intensity = day ? Mathf.Lerp(0.55f, 0.85f, elev) : 0.28f;
            sun.color = day ? Color.Lerp(Palette.Hex("fff3e0"), Palette.Hex("ffd2b0"), dusk) : Palette.Hex("aab4ff");
            // surface shaders add ambient on top of direct light, so ambient stays well below 1
            RenderSettings.ambientSkyColor = (day ? Color.Lerp(Palette.Hex("e6f2fb"), Palette.Hex("f5dccf"), dusk) : Palette.Hex("4a4f7a")) * 0.5f;
            RenderSettings.ambientEquatorColor = (day ? Palette.Hex("f3ead8") : Palette.Hex("3b3f63")) * 0.42f;
            RenderSettings.ambientGroundColor = (day ? Palette.Hex("c9b98f") : Palette.Hex("2a2c40")) * 0.3f;
        }

        void Update()
        {
            foreach (var c in clouds)
            {
                c.position += Vector3.right * Time.deltaTime * 1.2f;
                if (c.position.x > 260) c.position -= Vector3.right * 340;
            }
            if (!flock.gameObject.activeSelf && Time.time > nextFlock && !Night)
            {
                var w = World.Instance;
                var f = w != null && w.Lanes.Count > 0 && w.Lanes[0] != null ? w.Lanes[0].Field : null;
                if (f != null && f.Header != null)
                {
                    float z = f.Origin.z - Random.Range(0.1f, 0.9f) * f.Rows;
                    flock.position = new Vector3(f.Origin.x - 30, 18 + Random.Range(0, 6f), z);
                    flockVel = new Vector3(9f, 0, Random.Range(-1.5f, 1.5f));
                    flock.rotation = Quaternion.Euler(0, -Mathf.Atan2(flockVel.z, flockVel.x) * Mathf.Rad2Deg, 0);
                    flock.gameObject.SetActive(true);
                }
                nextFlock = Time.time + Random.Range(35f, 80f);
            }
            if (flock.gameObject.activeSelf)
            {
                flock.position += flockVel * Time.deltaTime;
                float flap = Mathf.Sin(Time.time * 10f) * 28f;
                for (int i = 0; i < wings.Count; i++) wings[i].localEulerAngles = new Vector3(i % 2 == 0 ? flap : -flap, 0, 0);
                var w = World.Instance;
                var f = w != null && w.Lanes.Count > 0 && w.Lanes[0] != null ? w.Lanes[0].Field : null;
                if (f == null || flock.position.x > f.Origin.x + f.Cols + 40) flock.gameObject.SetActive(false);
            }
        }
    }
}
