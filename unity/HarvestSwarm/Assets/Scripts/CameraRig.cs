// camera modes: orbit (1), top-down orthographic (2), isometric (3), follow agent (4).
// transitions are smoothed in perspective; orthographic switches on only once the
// camera has settled, with the ortho size matched to the perspective framing.
using UnityEngine;

namespace HarvestSwarm
{
    public class CameraRig : MonoBehaviour
    {
        public enum ModeKind { Orbit, Top, Iso, Follow }
        public ModeKind Mode = ModeKind.Orbit;
        public Camera[] Cams = new Camera[2];
        public Camera Minimap;
        public RenderTexture MinimapTexture;
        public AgentView Followed;
        public float Drift;

        float yaw = 30, pitch = 42, dist = 60;
        Vector3 pivot;
        const float Fov = 35f;
        readonly Vector3[] pos = new Vector3[2];
        readonly Quaternion[] rot = new Quaternion[2];
        float settle;
        public const int CloudLayer = 8;

        void Awake()
        {
            for (int k = 0; k < 2; k++)
            {
                var cam = new GameObject("Camera" + k).AddComponent<Camera>();
                cam.transform.SetParent(transform, false);
                cam.fieldOfView = Fov;
                cam.nearClipPlane = 0.3f;
                cam.farClipPlane = 1200f;
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.allowMSAA = true;
                Cams[k] = cam;
                if (k == 0) { cam.tag = "MainCamera"; cam.gameObject.AddComponent<AudioListener>(); }
            }
            Cams[1].enabled = false;
            MinimapTexture = new RenderTexture(320, 320, 16) { antiAliasing = 2 };
            Minimap = new GameObject("Minimap").AddComponent<Camera>();
            Minimap.transform.SetParent(transform, false);
            Minimap.orthographic = true;
            Minimap.targetTexture = MinimapTexture;
            Minimap.clearFlags = CameraClearFlags.SolidColor;
            Minimap.backgroundColor = Palette.Hex("bfe3a8");
            Minimap.cullingMask = ~(1 << CloudLayer);
            QualitySettings.antiAliasing = 4;
        }

        public void SetMode(ModeKind m)
        {
            Mode = m;
            settle = 0;
            if (m == ModeKind.Follow && Followed == null) Followed = FirstAgent();
        }

        AgentView FirstAgent()
        {
            var w = World.Instance;
            if (w == null || w.Lanes.Count == 0 || w.Lanes[0] == null) return null;
            foreach (var a in w.Lanes[0].Agents.Values) return a;
            return null;
        }

        void LateUpdate()
        {
            var w = World.Instance;
            if (w == null || w.Lanes.Count == 0 || w.Lanes[0] == null || w.Lanes[0].Field.Header == null) return;
            int lanes = w.Lanes.Count;
            Cams[1].enabled = lanes > 1;
            Cams[0].rect = lanes > 1 ? new Rect(0, 0, 0.5f, 1) : new Rect(0, 0, 1, 1);
            Cams[1].rect = new Rect(0.5f, 0, 0.5f, 1);
            HandleInput(w);
            yaw += Drift * Time.deltaTime;

            for (int k = 0; k < lanes && k < 2; k++)
            {
                var lane = w.Lanes[k];
                if (lane == null) continue;
                var f = lane.Field;
                Vector3 center = f.Origin + new Vector3(f.Cols / 2f, 0, -f.Rows / 2f);
                float span = Mathf.Max(f.Cols, f.Rows * (lanes > 1 ? 1.1f : 1.7f));
                Vector3 targetPos;
                Quaternion targetRot;
                switch (Mode)
                {
                    case ModeKind.Top:
                        targetRot = Quaternion.Euler(90, 0, 0);
                        targetPos = center + pivot + Vector3.up * FitDistance(span * 0.5f);
                        break;
                    case ModeKind.Iso:
                        targetRot = Quaternion.Euler(35.264f, 45, 0);
                        targetPos = center + pivot - targetRot * Vector3.forward * FitDistance(span * 0.55f);
                        break;
                    case ModeKind.Follow:
                        var a = Followed != null && k == 0 ? Followed : (Followed != null ? w.Find(f, Followed.Id) : null);
                        var t = a != null ? a.transform : f.transform;
                        // high and steep so props never come between the camera and the machine
                        targetRot = Quaternion.Euler(42, t.eulerAngles.y + 20f, 0);
                        targetPos = t.position + Vector3.up * 0.4f - targetRot * Vector3.forward * 13f;
                        break;
                    default:
                        targetRot = Quaternion.Euler(pitch, yaw, 0);
                        targetPos = center + pivot - targetRot * Vector3.forward * dist * span / 60f;
                        break;
                }
                float s = 1 - Mathf.Exp(-(Mode == ModeKind.Follow ? 4f : 6f) * Time.deltaTime);
                pos[k] = pos[k] == Vector3.zero ? targetPos : Vector3.Lerp(pos[k], targetPos, s);
                rot[k] = Quaternion.Slerp(rot[k] == default ? targetRot : rot[k], targetRot, s);
                var cam = Cams[k];
                cam.transform.SetPositionAndRotation(pos[k], rot[k]);
                bool ortho = (Mode == ModeKind.Top || Mode == ModeKind.Iso) && (pos[k] - targetPos).magnitude < 0.05f * span;
                cam.orthographic = ortho;
                if (ortho)
                {
                    float d = (Mode == ModeKind.Top) ? FitDistance(span * 0.5f) : FitDistance(span * 0.55f);
                    cam.orthographicSize = d * Mathf.Tan(Fov * 0.5f * Mathf.Deg2Rad);
                }
                // clouds are scenery: never in the reading views
                cam.cullingMask = (Mode == ModeKind.Top || Mode == ModeKind.Follow) ? ~(1 << CloudLayer) : ~0;
                cam.backgroundColor = w.Sky.SkyColor;
            }
            var f0 = w.Lanes[0].Field;
            Minimap.transform.SetPositionAndRotation(f0.Origin + new Vector3(f0.Cols / 2f, 120, -f0.Rows / 2f), Quaternion.Euler(90, 0, 0));
            Minimap.orthographicSize = Mathf.Max(f0.Rows, f0.Cols) * 0.55f;
        }

        static float FitDistance(float half) => half / Mathf.Tan(Fov * 0.5f * Mathf.Deg2Rad);

        void HandleInput(World w)
        {
            if (Input.GetKeyDown(KeyCode.Alpha1)) SetMode(ModeKind.Orbit);
            if (Input.GetKeyDown(KeyCode.Alpha2)) SetMode(ModeKind.Top);
            if (Input.GetKeyDown(KeyCode.Alpha3)) SetMode(ModeKind.Iso);
            if (Input.GetKeyDown(KeyCode.Alpha4)) SetMode(ModeKind.Follow);
            if (Input.GetKeyDown(KeyCode.Tab)) CycleFollow(w);
            bool overUi = w.Hud != null && w.Hud.PointerOverUi();
            if (Mode == ModeKind.Orbit && !overUi)
            {
                if (Input.GetMouseButton(1)) { yaw += Input.GetAxis("Mouse X") * 4f; pitch = Mathf.Clamp(pitch - Input.GetAxis("Mouse Y") * 3f, 12, 85); }
                dist = Mathf.Clamp(dist * (1 - Input.mouseScrollDelta.y * 0.08f), 12, 160);
            }
            if (!overUi && (Mode == ModeKind.Orbit || Mode == ModeKind.Top || Mode == ModeKind.Iso))
            {
                Vector3 fwd = Quaternion.Euler(0, Mode == ModeKind.Orbit ? yaw : Mode == ModeKind.Iso ? 45 : 0, 0) * Vector3.forward;
                Vector3 right = Vector3.Cross(Vector3.up, fwd);
                float pan = 30f * Time.deltaTime;
                if (Input.GetKey(KeyCode.W)) pivot += fwd * pan;
                if (Input.GetKey(KeyCode.S)) pivot -= fwd * pan;
                if (Input.GetKey(KeyCode.D)) pivot += right * pan;
                if (Input.GetKey(KeyCode.A)) pivot -= right * pan;
                if (Input.GetMouseButton(2)) pivot -= (right * Input.GetAxis("Mouse X") + fwd * Input.GetAxis("Mouse Y")) * 0.8f;
                if (Input.GetKeyDown(KeyCode.R)) pivot = Vector3.zero;
            }
            if (Input.GetMouseButtonDown(0) && !overUi)
            {
                foreach (var cam in Cams)
                {
                    if (!cam.enabled || !cam.pixelRect.Contains(Input.mousePosition)) continue;
                    if (Physics.Raycast(cam.ScreenPointToRay(Input.mousePosition), out var hit, 2000f))
                    {
                        var a = hit.collider.GetComponentInParent<AgentView>();
                        if (a != null) { Followed = a; w.Hud.Select(a); }
                    }
                }
            }
        }

        void CycleFollow(World w)
        {
            if (w.Lanes.Count == 0 || w.Lanes[0] == null) return;
            var list = new System.Collections.Generic.List<AgentView>(w.Lanes[0].Agents.Values);
            if (list.Count == 0) return;
            int i = Followed == null ? -1 : list.IndexOf(Followed);
            Followed = list[(i + 1) % list.Count];
            w.Hud.Select(Followed);
            if (Mode != ModeKind.Follow) SetMode(ModeKind.Follow);
        }
    }
}
