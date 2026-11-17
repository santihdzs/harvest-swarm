// the scene manager. feeds lanes (one field + its machines each) from the live
// python bridge, or from recorded json replays when the bridge is not reachable.
using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace HarvestSwarm
{
    public class Lane
    {
        public int Index;
        public FieldView Field;
        public readonly Dictionary<string, AgentView> Agents = new Dictionary<string, AgentView>();
        public FrameDto Last;
        public MetricsDto Metrics = new MetricsDto();
        public SummaryDto Summary;
        public string Policy;
        public float LastFrameAt;
        public float Interval = 0.05f;
        public ReplayDto Replay;
        public int ReplayIndex;
        public float ReplayTick;
    }

    public class World : MonoBehaviour
    {
        public static World Instance;
        public static readonly int[] Speeds = { 0, 1, 4, 16 };
        static readonly Dictionary<int, int> TicksPerSecond = new Dictionary<int, int> { { 0, 0 }, { 1, 5 }, { 4, 20 }, { 16, 80 } };

        public readonly List<Lane> Lanes = new List<Lane>();
        public SimClient Client;
        public string Mode = "CONNECTING";
        public int Speed = 1;
        public bool Paused;
        public bool Stale;
        public StartParams Params = new StartParams();
        public string[] Policies = { "nearest", "fullest", "earliest_fill", "auction", "learned", "gphh", "selection_hh", "supervisor" };
        public string LastError = "";
        public event Action LanesChanged;

        public CameraRig Rig;
        public Hud Hud;
        public Ambience Sky;
        float connectStarted;
        string url = "ws://127.0.0.1:8765";
        readonly List<string> replayPaths = new List<string>();

        void Awake()
        {
            Instance = this;
            Application.targetFrameRate = 60;
            QualitySettings.shadowDistance = 160;
            QualitySettings.shadows = ShadowQuality.All;
            QualitySettings.shadowResolution = ShadowResolution.High;
            var args = Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i] == "-replay" || args[i] == "-replayB") replayPaths.Add(args[i + 1]);
                if (args[i] == "-url") url = args[i + 1];
            }
            Rig = new GameObject("CameraRig").AddComponent<CameraRig>();
            Sky = new GameObject("Ambience").AddComponent<Ambience>();
            Hud = new GameObject("Hud").AddComponent<Hud>();
            Capture.MaybeStart(this);
        }

        void Start()
        {
            if (replayPaths.Count > 0) { LoadReplays(replayPaths); return; }
            Client = new SimClient();
            Client.Connect(url, 2.5f);
            connectStarted = Time.time;
        }

        void OnDestroy() { Client?.Dispose(); }

        public void LoadReplays(List<string> paths)
        {
            ClearLanes();
            Mode = "REPLAY";
            for (int k = 0; k < paths.Count; k++)
            {
                var text = File.ReadAllText(paths[k]);
                var rep = JsonUtility.FromJson<ReplayDto>(text);
                var lane = NewLane(rep.field, k);
                lane.Replay = rep;
                lane.Policy = rep.field.policy;
                lane.Summary = rep.summary;
            }
            LanesChanged?.Invoke();
        }

        void LoadDefaultReplays()
        {
            var dir = Path.Combine(Application.streamingAssetsPath, "replays");
            var list = new List<string>();
            var a = Path.Combine(dir, Params.split ? "split_a.json" : "default.json");
            if (File.Exists(a)) list.Add(a);
            var b = Path.Combine(dir, "split_b.json");
            if (Params.split && File.Exists(b)) list.Add(b);
            if (list.Count > 0) LoadReplays(list);
            else LastError = "no bridge and no replay found in StreamingAssets/replays";
        }

        void ClearLanes()
        {
            foreach (var l in Lanes) if (l.Field != null) Destroy(l.Field.gameObject);
            Lanes.Clear();
        }

        Lane NewLane(FieldHeader h, int index)
        {
            var go = new GameObject("lane" + index);
            go.transform.position = new Vector3(index * (h.cols + 40), 0, 0);
            var field = go.AddComponent<FieldView>();
            field.Build(h);
            var lane = new Lane { Index = index, Field = field, Policy = h.policy };
            foreach (var m in h.agents) lane.Agents[m.id] = AgentView.Create(go.transform, field, m);
            while (Lanes.Count <= index) Lanes.Add(null);
            Lanes[index] = lane;
            field.SetGrid(Hud != null && Hud.GridOn);
            field.SetHeat(Hud != null && Hud.HeatOn);
            return lane;
        }

        public AgentView Find(FieldView f, string id)
        {
            if (string.IsNullOrEmpty(id)) return null;
            foreach (var l in Lanes)
                if (l != null && l.Field == f && l.Agents.TryGetValue(id, out var v)) return v;
            return null;
        }

        void Update()
        {
            if (Client != null)
            {
                if (Client.State == SimClient.Status.Offline && Mode != "REPLAY")
                {
                    Mode = "REPLAY";
                    LoadDefaultReplays();
                }
                else if (Client.State == SimClient.Status.Live && Mode == "CONNECTING")
                {
                    Mode = "LIVE";
                    Client.Send("start", Params);
                    Client.Send("control", new ControlParams { speed = Speed, paused = Paused });
                }
                while (Client.Inbox.TryDequeue(out var env)) Handle(env);
            }
            if (Mode == "REPLAY") StepReplays();
            Stale = Mode == "LIVE" && !Paused && Lanes.Count > 0 && Lanes.TrueForAll(l => l != null && Time.time - l.LastFrameAt > 2f)
                    && Lanes.Exists(l => l.Summary == null);
            var first = Lanes.Count > 0 ? Lanes[0] : null;
            if (first != null && first.Last != null)
            {
                Sky.SetHour(first.Last.hour);
                foreach (var l in Lanes)
                    if (l != null) foreach (var a in l.Agents.Values) a.SetNight(first.Last.night);
            }
        }

        void Handle(Envelope env)
        {
            switch (env.type)
            {
                case "hello":
                    var hello = JsonUtility.FromJson<HelloDto>(env.body);
                    if (hello.policies != null && hello.policies.Length > 0) Policies = hello.policies;
                    break;
                case "field":
                    var h = JsonUtility.FromJson<FieldHeader>(env.body);
                    if (h.lane == 0) ClearLanes();
                    NewLane(h, h.lane);
                    LanesChanged?.Invoke();
                    break;
                case "frame":
                    var f = JsonUtility.FromJson<FrameDto>(env.body);
                    if (f.lane < Lanes.Count && Lanes[f.lane] != null) ApplyFrame(Lanes[f.lane], f, 1f / 20f);
                    break;
                case "summary":
                    var s = JsonUtility.FromJson<SummaryDto>(env.body);
                    if (s.lane < Lanes.Count && Lanes[s.lane] != null) Lanes[s.lane].Summary = s;
                    break;
                case "error":
                    LastError = JsonUtility.FromJson<ErrorDto>(env.body).reason;
                    break;
            }
        }

        void ApplyFrame(Lane lane, FrameDto f, float interval)
        {
            lane.Field.Apply(f.cells);
            float now = Time.time;
            lane.Interval = interval;
            lane.LastFrameAt = now;
            lane.Last = f;
            if (f.HasMetrics) lane.Metrics = f.metrics;
            lane.Field.SetDelivered(lane.Metrics.delivered_t);
            if (f.agents == null) return;
            foreach (var a in f.agents)
                if (lane.Agents.TryGetValue(a.id, out var view)) view.Push(a, now, interval, f.tick);
        }

        void StepReplays()
        {
            if (Paused) return;
            float tps = TicksPerSecond[Speed];
            foreach (var lane in Lanes)
            {
                if (lane?.Replay?.frames == null || lane.ReplayIndex >= lane.Replay.frames.Length) continue;
                lane.ReplayTick += tps * Time.deltaTime;
                FrameDto latest = null;
                var cells = new List<CellDto>();
                while (lane.ReplayIndex < lane.Replay.frames.Length && lane.Replay.frames[lane.ReplayIndex].tick <= lane.ReplayTick)
                {
                    latest = lane.Replay.frames[lane.ReplayIndex++];
                    if (latest.cells != null) cells.AddRange(latest.cells);
                    if (latest.HasMetrics) lane.Metrics = latest.metrics;
                }
                if (latest == null) continue;
                latest.cells = cells.ToArray();
                ApplyFrame(lane, latest, Mathf.Max(Time.deltaTime, 1f / Mathf.Max(1f, tps)));
            }
        }

        // jump replays to a fraction of their length, applying every cell change on the way
        public void Seek(float fraction)
        {
            foreach (var lane in Lanes)
            {
                if (lane?.Replay?.frames == null || lane.Replay.frames.Length == 0) continue;
                int target = Mathf.Clamp((int)(fraction * lane.Replay.frames.Length), 0, lane.Replay.frames.Length - 1);
                if (target < lane.ReplayIndex) { lane.ReplayIndex = 0; lane.Field.Build(lane.Replay.field); }
                var cells = new List<CellDto>();
                FrameDto latest = null;
                while (lane.ReplayIndex <= target)
                {
                    latest = lane.Replay.frames[lane.ReplayIndex++];
                    if (latest.cells != null) cells.AddRange(latest.cells);
                    if (latest.HasMetrics) lane.Metrics = latest.metrics;
                }
                if (latest == null) continue;
                lane.ReplayTick = latest.tick;
                latest.cells = cells.ToArray();
                ApplyFrame(lane, latest, 0.02f);
            }
        }

        // first replay fraction after `from` at which agent `id` enters `phase`
        public float FindPhase(string id, string phase, float from)
        {
            var fr = Lanes.Count > 0 ? Lanes[0]?.Replay?.frames : null;
            if (fr == null) return from;
            for (int i = (int)(from * fr.Length); i < fr.Length; i++)
                foreach (var a in fr[i].agents)
                    if (a.id == id && a.phase == phase) return i / (float)fr.Length;
            return from;
        }

        public float ReplayFraction(int lane = 0)
        {
            if (lane >= Lanes.Count || Lanes[lane]?.Replay?.frames == null) return 0;
            return Lanes[lane].ReplayIndex / (float)Mathf.Max(1, Lanes[lane].Replay.frames.Length);
        }

        public void SetSpeed(int s)
        {
            Speed = s == 0 ? Speed : s;
            Paused = s == 0;
            Client?.Send("control", new ControlParams { speed = Speed, paused = Paused });
        }

        public void TogglePause()
        {
            Paused = !Paused;
            Client?.Send("control", new ControlParams { speed = Speed, paused = Paused });
        }

        public void Restart()
        {
            if (Mode == "LIVE" && Client != null && Client.State == SimClient.Status.Live)
            {
                Client.Send("start", Params);
                return;
            }
            // replay mode: rewind the recorded runs
            if (replayPaths.Count > 0) LoadReplays(replayPaths);
            else LoadDefaultReplays();
        }
    }

    public static class Boot
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Init()
        {
            if (UnityEngine.Object.FindAnyObjectByType<World>() == null)
                new GameObject("HarvestSwarm").AddComponent<World>();
        }
    }
}
