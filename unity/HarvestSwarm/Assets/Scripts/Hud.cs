// technical hud, built in code with ui toolkit: clock, coverage, live J with its
// per-term breakdown, fleet cards, agent info card, minimap, speed and camera
// controls, policy selector and a scenario panel that restarts the run.
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace HarvestSwarm
{
    public class Hud : MonoBehaviour
    {
        public bool GridOn = true, HeatOn, MiniOn = true, HelpOn;
        UIDocument doc;
        VisualElement root, jBars, fleet, card, scenario, minimap, help, stale;
        Label clock, mode, policyLbl, coverageLbl, jTotal, kpis, cardText, summaryLbl;
        VisualElement coverageFill;
        readonly Label[] termVals = new Label[8];
        readonly VisualElement[] termFill = new VisualElement[8];
        readonly Dictionary<string, (Label name, VisualElement load, VisualElement fuel, Label state)> rows =
            new Dictionary<string, (Label, VisualElement, VisualElement, Label)>();
        readonly List<Button> speedBtns = new List<Button>();
        readonly List<Button> camBtns = new List<Button>();
        AgentView selected;
        Font font;
        static readonly string[] Sides = { "west", "north", "east", "south" };

        void Awake()
        {
            font = Resources.Load<Font>("Fonts/Nunito");
            var ps = ScriptableObject.CreateInstance<PanelSettings>();
            ps.scaleMode = PanelScaleMode.ScaleWithScreenSize;
            ps.referenceResolution = new Vector2Int(1600, 900);
            ps.match = 0.5f;
            ps.themeStyleSheet = ScriptableObject.CreateInstance<ThemeStyleSheet>();
            var go = new GameObject("ui");
            go.transform.SetParent(transform, false);
            go.SetActive(false);
            doc = go.AddComponent<UIDocument>();
            doc.panelSettings = ps;
            go.SetActive(true);
            Build();
        }

        void Start()
        {
            World.Instance.LanesChanged += RebuildFleet;
            RebuildFleet();                     // replays may have loaded before this subscription
            minimap.style.backgroundImage = Background.FromRenderTexture(World.Instance.Rig.MinimapTexture);
        }

        // building blocks

        VisualElement Card(VisualElement parent, float width)
        {
            var c = new VisualElement();
            c.style.backgroundColor = new Color(1, 1, 1, 0.9f);
            Radius(c, 14);
            c.style.paddingLeft = c.style.paddingRight = 12;
            c.style.paddingTop = c.style.paddingBottom = 10;
            c.style.marginBottom = 8;
            if (width > 0) c.style.width = width;
            c.style.borderBottomColor = c.style.borderTopColor = c.style.borderLeftColor = c.style.borderRightColor = new Color(0.2f, 0.19f, 0.2f, 0.08f);
            c.style.borderBottomWidth = c.style.borderTopWidth = c.style.borderLeftWidth = c.style.borderRightWidth = 1;
            parent.Add(c);
            return c;
        }

        static void Radius(VisualElement e, float r)
        {
            e.style.borderTopLeftRadius = e.style.borderTopRightRadius = e.style.borderBottomLeftRadius = e.style.borderBottomRightRadius = r;
        }

        Label Text(VisualElement parent, string s, int size = 13, bool bold = false, Color? c = null)
        {
            var l = new Label(s);
            l.style.fontSize = size;
            l.style.color = c ?? Palette.Ink;
            l.style.unityFontStyleAndWeight = bold ? FontStyle.Bold : FontStyle.Normal;
            l.style.marginBottom = 1;
            l.style.whiteSpace = WhiteSpace.Normal;
            parent.Add(l);
            return l;
        }

        VisualElement Bar(VisualElement parent, Color c, out VisualElement fill, float h = 6)
        {
            var track = new VisualElement();
            track.style.height = h;
            track.style.flexGrow = 1;
            track.style.backgroundColor = new Color(0.2f, 0.19f, 0.2f, 0.08f);
            Radius(track, h / 2);
            fill = new VisualElement();
            fill.style.height = h;
            fill.style.width = Length.Percent(0);
            fill.style.backgroundColor = c;
            Radius(fill, h / 2);
            track.Add(fill);
            parent.Add(track);
            return track;
        }

        Button Btn(VisualElement parent, string s, System.Action onClick, float minW = 34)
        {
            var b = new Button(onClick) { text = s };
            b.style.fontSize = 13;
            b.style.color = Palette.Ink;
            b.style.backgroundColor = new Color(1, 1, 1, 0.95f);
            Radius(b, 10);
            b.style.minWidth = minW;
            b.style.height = 28;
            b.style.marginLeft = b.style.marginRight = 2;
            b.style.paddingLeft = b.style.paddingRight = 8;
            b.style.borderBottomWidth = b.style.borderTopWidth = b.style.borderLeftWidth = b.style.borderRightWidth = 1;
            b.style.borderBottomColor = b.style.borderTopColor = b.style.borderLeftColor = b.style.borderRightColor = new Color(0.2f, 0.19f, 0.2f, 0.12f);
            b.style.unityTextAlign = TextAnchor.MiddleCenter;
            parent.Add(b);
            return b;
        }

        static VisualElement RowBox(VisualElement parent)
        {
            var r = new VisualElement();
            r.style.flexDirection = FlexDirection.Row;
            r.style.alignItems = Align.Center;
            r.style.marginBottom = 3;
            parent.Add(r);
            return r;
        }

        static void Highlight(Button b, bool on)
        {
            b.style.backgroundColor = on ? Palette.Accent : new Color(1, 1, 1, 0.95f);
            b.style.color = on ? Color.white : Palette.Ink;
        }

        // layout

        void Build()
        {
            root = doc.rootVisualElement;
            root.style.unityFontDefinition = new StyleFontDefinition(FontDefinition.FromFont(font));
            root.pickingMode = PickingMode.Ignore;

            var left = new VisualElement();
            left.style.position = Position.Absolute;
            left.style.left = 14; left.style.top = 14;
            left.pickingMode = PickingMode.Ignore;
            root.Add(left);

            var head = Card(left, 300);
            Text(head, "harvest-swarm", 18, true, Palette.Accent);
            mode = Text(head, "connecting", 12);
            policyLbl = Text(head, "", 12);
            clock = Text(head, "08:00", 22, true);
            var cov = RowBox(head);
            coverageLbl = Text(cov, "coverage 0 %", 12);
            coverageLbl.style.width = 110;
            Bar(cov, Palette.Lime, out coverageFill, 8);

            var jcard = Card(left, 300);
            jTotal = Text(jcard, "J = 0 MXN", 16, true);
            jBars = new VisualElement();
            jcard.Add(jBars);
            for (int k = 0; k < 8; k++)
            {
                var r = RowBox(jBars);
                var name = Text(r, Palette.TermNames[k], 11);
                name.style.width = 62;
                Bar(r, Palette.Terms[k], out termFill[k], 7);
                termVals[k] = Text(r, "0", 11);
                termVals[k].style.width = 70;
                termVals[k].style.unityTextAlign = TextAnchor.MiddleRight;
            }
            kpis = Text(jcard, "", 11);

            fleet = new VisualElement();
            fleet.style.position = Position.Absolute;
            fleet.style.right = 14; fleet.style.top = 14;
            fleet.style.width = 270;
            fleet.pickingMode = PickingMode.Ignore;
            root.Add(fleet);

            card = Card(root, 270);
            card.style.position = Position.Absolute;
            card.style.right = 14; card.style.bottom = 70;
            cardText = Text(card, "", 12);
            card.style.display = DisplayStyle.None;

            minimap = new VisualElement();
            minimap.style.position = Position.Absolute;
            minimap.style.left = 14; minimap.style.bottom = 64;
            minimap.style.width = 200; minimap.style.height = 200;
            Radius(minimap, 14);
            minimap.style.overflow = Overflow.Hidden;
            minimap.style.borderBottomWidth = minimap.style.borderTopWidth = minimap.style.borderLeftWidth = minimap.style.borderRightWidth = 3;
            minimap.style.borderBottomColor = minimap.style.borderTopColor = minimap.style.borderLeftColor = minimap.style.borderRightColor = Color.white;
            root.Add(minimap);

            var bar = new VisualElement();
            bar.style.position = Position.Absolute;
            bar.style.bottom = 14; bar.style.left = 0; bar.style.right = 0;
            bar.style.flexDirection = FlexDirection.Row;
            bar.style.justifyContent = Justify.Center;
            bar.pickingMode = PickingMode.Ignore;
            root.Add(bar);
            var pill = Card(bar, 0);
            pill.style.flexDirection = FlexDirection.Row;
            pill.style.marginBottom = 0;
            pill.style.paddingTop = pill.style.paddingBottom = 6;
            speedBtns.Add(Btn(pill, "II", () => World.Instance.SetSpeed(0)));
            speedBtns.Add(Btn(pill, "1x", () => World.Instance.SetSpeed(1)));
            speedBtns.Add(Btn(pill, "4x", () => World.Instance.SetSpeed(4)));
            speedBtns.Add(Btn(pill, "16x", () => World.Instance.SetSpeed(16)));
            Spacer(pill);
            camBtns.Add(Btn(pill, "orbit", () => World.Instance.Rig.SetMode(CameraRig.ModeKind.Orbit)));
            camBtns.Add(Btn(pill, "top", () => World.Instance.Rig.SetMode(CameraRig.ModeKind.Top)));
            camBtns.Add(Btn(pill, "iso", () => World.Instance.Rig.SetMode(CameraRig.ModeKind.Iso)));
            camBtns.Add(Btn(pill, "follow", () => World.Instance.Rig.SetMode(CameraRig.ModeKind.Follow)));
            Spacer(pill);
            Btn(pill, "grid", ToggleGrid);
            Btn(pill, "heat", ToggleHeat);
            Btn(pill, "map", () => { MiniOn = !MiniOn; minimap.style.display = MiniOn ? DisplayStyle.Flex : DisplayStyle.None; });
            Spacer(pill);
            Btn(pill, "policy", CyclePolicy);
            Btn(pill, "split", () => { var w = World.Instance; w.Params.split = !w.Params.split; w.Restart(); });
            Btn(pill, "scenario", () => scenario.style.display = scenario.style.display == DisplayStyle.None ? DisplayStyle.Flex : DisplayStyle.None);
            Btn(pill, "?", () => { HelpOn = !HelpOn; help.style.display = HelpOn ? DisplayStyle.Flex : DisplayStyle.None; });

            BuildScenario();
            help = Card(root, 360);
            help.style.position = Position.Absolute;
            help.style.left = 620; help.style.top = 120;
            Text(help, "keys", 14, true);
            Text(help, "1 orbit   2 top-down   3 isometric   4 follow\nTab next machine   click a machine for its card\nright drag rotate, wheel zoom, WASD or middle drag pan, R recentre\nSpace pause   G grid   H compaction heatmap   M minimap", 12);
            help.style.display = DisplayStyle.None;

            stale = Card(root, 0);
            stale.style.position = Position.Absolute;
            stale.style.top = 14; stale.style.left = 700;
            stale.style.backgroundColor = Palette.Coral;
            Text(stale, "no telemetry for 2 s: holding last known poses", 12, true, Color.white);
            stale.style.display = DisplayStyle.None;

            summaryLbl = Text(Card(root, 0), "", 12);
            summaryLbl.parent.style.position = Position.Absolute;
            summaryLbl.parent.style.top = 14; summaryLbl.parent.style.left = 330;
            summaryLbl.parent.style.display = DisplayStyle.None;
        }

        static void Spacer(VisualElement p)
        {
            var s = new VisualElement();
            s.style.width = 10;
            p.Add(s);
        }

        void BuildScenario()
        {
            scenario = Card(root, 300);
            scenario.style.position = Position.Absolute;
            scenario.style.left = 330; scenario.style.bottom = 64;
            scenario.style.display = DisplayStyle.None;
            Text(scenario, "scenario", 14, true);
            var p = World.Instance != null ? World.Instance.Params : new StartParams();
            Stepper("rows", () => p.rows, v => p.rows = Mathf.Clamp(v, 8, 80), 2);
            Stepper("cols", () => p.cols, v => p.cols = Mathf.Clamp(v, 8, 120), 2);
            Stepper("harvesters", () => p.harvesters, v => p.harvesters = Mathf.Clamp(v, 1, 6), 1);
            Stepper("carts", () => p.carts, v => p.carts = Mathf.Clamp(v, 1, 8), 1);
            Stepper("obstacles %", () => p.obstacle_pct, v => p.obstacle_pct = Mathf.Clamp(v, 0, 20), 1);
            Stepper("silo road m", () => p.silo_road_m, v => p.silo_road_m = Mathf.Clamp(v, 0, 6000), 250);
            Stepper("fuel tank l", () => p.fuel_tank_l, v => p.fuel_tank_l = Mathf.Clamp(v, 20, 1500), 50);
            Stepper("combine tank l", () => p.harvester_tank_l, v => p.harvester_tank_l = Mathf.Clamp(v, 4000, 16000), 500);
            Stepper("cart l", () => p.cart_capacity_l, v => p.cart_capacity_l = Mathf.Clamp(v, 15000, 60000), 2500);
            Stepper("start hour", () => (int)p.start_hour, v => p.start_hour = Mathf.Repeat(v, 24), 1);
            Stepper("seed", () => p.seed, v => p.seed = Mathf.Max(0, v), 1);
            var r = RowBox(scenario);
            var side = Text(r, "silo side  " + p.silo_side, 12);
            side.style.width = 150;
            Btn(r, "change", () => { p.silo_side = Sides[(System.Array.IndexOf(Sides, p.silo_side) + 1) % 4]; side.text = "silo side  " + p.silo_side; });
            var go = RowBox(scenario);
            var restart = Btn(go, "restart with these settings", () => World.Instance.Restart(), 240);
            restart.style.backgroundColor = Palette.Accent;
            restart.style.color = Color.white;
        }

        void Stepper(string name, System.Func<int> get, System.Action<int> set, int step)
        {
            var r = RowBox(scenario);
            var l = Text(r, name, 12);
            l.style.width = 120;
            var val = Text(r, get().ToString(), 12, true);
            val.style.width = 60;
            Btn(r, "-", () => { set(get() - step); val.text = get().ToString(); });
            Btn(r, "+", () => { set(get() + step); val.text = get().ToString(); });
        }

        void RebuildFleet()
        {
            fleet.Clear();
            rows.Clear();
            var w = World.Instance;
            foreach (var lane in w.Lanes)
            {
                if (lane == null) continue;
                var c = Card(fleet, 0);
                Text(c, w.Lanes.Count > 1 ? $"lane {lane.Index + 1}: {lane.Policy}" : "fleet", 13, true);
                foreach (var a in lane.Agents.Values)
                {
                    var r = RowBox(c);
                    var dot = new VisualElement();
                    dot.style.width = dot.style.height = 10;
                    Radius(dot, 5);
                    dot.style.backgroundColor = a.Harvester ? Palette.Lime : Palette.Teal;
                    dot.style.marginRight = 6;
                    r.Add(dot);
                    var name = Text(r, a.Id, 12, true);
                    name.style.width = 30;
                    var bars = new VisualElement();
                    bars.style.flexGrow = 1;
                    r.Add(bars);
                    Bar(bars, Palette.Orange, out var load, 6);
                    bars.Add(new VisualElement { style = { height = 3 } });
                    Bar(bars, Palette.Blue, out var fuel, 4);
                    var st = Text(r, "", 10);
                    st.style.width = 82;
                    st.style.unityTextAlign = TextAnchor.MiddleRight;
                    var view = a;
                    r.RegisterCallback<ClickEvent>(_ => { Select(view); World.Instance.Rig.Followed = view; });
                    rows[lane.Index + ":" + a.Id] = (name, load, fuel, st);
                }
            }
        }

        public void Select(AgentView a)
        {
            selected = a;
            card.style.display = a == null ? DisplayStyle.None : DisplayStyle.Flex;
        }

        public bool PointerOverUi()
        {
            if (root?.panel == null) return false;
            var p = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(Input.mousePosition.x, Screen.height - Input.mousePosition.y));
            var picked = root.panel.Pick(p);
            return picked != null && picked != root;
        }

        void ToggleGrid() => SetGrid(!GridOn);

        public void SetGrid(bool on)
        {
            GridOn = on;
            foreach (var l in World.Instance.Lanes) l?.Field.SetGrid(GridOn);
        }

        void ToggleHeat() => SetHeat(!HeatOn);

        public void SetHeat(bool on)
        {
            HeatOn = on;
            foreach (var l in World.Instance.Lanes) l?.Field.SetHeat(HeatOn);
        }

        void CyclePolicy()
        {
            var w = World.Instance;
            int i = System.Array.IndexOf(w.Policies, w.Params.policy);
            w.Params.policy = w.Policies[(i + 1) % w.Policies.Length];
            w.Restart();
        }

        static string Money(float v) => v >= 1000 ? (v / 1000f).ToString("0.0") + "k" : v.ToString("0");

        void Update()
        {
            var w = World.Instance;
            if (w == null) return;
            if (Input.GetKeyDown(KeyCode.G)) ToggleGrid();
            if (Input.GetKeyDown(KeyCode.H)) ToggleHeat();
            if (Input.GetKeyDown(KeyCode.M)) { MiniOn = !MiniOn; minimap.style.display = MiniOn ? DisplayStyle.Flex : DisplayStyle.None; }
            if (Input.GetKeyDown(KeyCode.Space)) w.TogglePause();
            if (Input.GetKeyDown(KeyCode.F1)) { HelpOn = !HelpOn; help.style.display = HelpOn ? DisplayStyle.Flex : DisplayStyle.None; }

            for (int k = 0; k < speedBtns.Count; k++) Highlight(speedBtns[k], k == 0 ? w.Paused : !w.Paused && World.Speeds[k] == w.Speed);
            for (int k = 0; k < camBtns.Count; k++) Highlight(camBtns[k], (int)w.Rig.Mode == k);
            stale.style.display = w.Stale ? DisplayStyle.Flex : DisplayStyle.None;

            if (w.Lanes.Count == 0 || w.Lanes[0] == null) { mode.text = w.Mode.ToLower() + (w.LastError != "" ? ": " + w.LastError : ""); return; }
            var lane = w.Lanes[0];
            var f = lane.Last;
            mode.text = (w.Mode == "LIVE" ? "live from python bridge" : "replay") + (w.Client != null && w.Client.Lost > 0 ? $"   lost {w.Client.Lost}" : "");
            policyLbl.text = "policy: " + (w.Lanes.Count > 1 ? lane.Policy + " vs " + w.Lanes[1].Policy : lane.Policy);
            if (f != null)
            {
                int hh = (int)f.hour, mm = (int)((f.hour - hh) * 60);
                clock.text = $"{hh:00}:{mm:00}  " + (f.night ? "night shift" : "day shift");
                clock.style.color = f.night ? Palette.Accent : Palette.Ink;
            }
            var m = lane.Metrics;
            coverageLbl.text = $"coverage {m.coverage * 100:0} %";
            coverageFill.style.width = Length.Percent(m.coverage * 100);
            jTotal.text = $"J = {m.J:N0} MXN";
            float[] t = { m.J_time, m.J_distance, m.J_collision, m.J_idle, m.J_fuel, m.J_soil, m.J_labour, m.J_crop };
            float max = 1;
            foreach (var v in t) max = Mathf.Max(max, Mathf.Abs(v));
            for (int k = 0; k < 8; k++)
            {
                termFill[k].style.width = Length.Percent(Mathf.Abs(t[k]) / max * 100);
                termVals[k].text = Money(t[k]);
            }
            kpis.text = $"collisions {m.collisions}   double passes {m.double_passes}\ncombine idle {m.idle_h:0.00} h   fuel {m.fuel_l:0} L\ndelivered {m.delivered_t:0.0} t   operators {Money(m.J_labour)} MXN";

            foreach (var l in w.Lanes)
            {
                if (l == null) continue;
                foreach (var a in l.Agents.Values)
                {
                    if (a.Data == null || !rows.TryGetValue(l.Index + ":" + a.Id, out var row)) continue;
                    row.load.style.width = Length.Percent(a.Data.cap > 0 ? a.Data.load / a.Data.cap * 100 : 0);
                    row.fuel.style.width = Length.Percent(a.Data.fuel_cap > 0 ? a.Data.fuel / a.Data.fuel_cap * 100 : 0);
                    row.state.text = a.Data.state.ToLower().Replace('_', ' ');
                }
            }
            if (selected != null && selected.Data != null)
            {
                var d = selected.Data;
                cardText.text = $"<b>{d.id}</b>  {(d.IsHarvester ? "CombineHarvester" : "GrainCartTractor")}\n" +
                                $"state {d.state.ToLower()}   cell ({d.row}, {d.col})\n" +
                                $"load {d.load / 1000f:0.0} / {d.cap / 1000f:0.0} t\nfuel {d.fuel:0} / {d.fuel_cap:0} L\n" +
                                (d.IsHarvester ? $"route {d.progress * 100:0} %   cart {(string.IsNullOrEmpty(d.server) ? "none" : d.server)}\n"
                                               : $"task {d.task}{(string.IsNullOrEmpty(d.serve) ? "" : " " + d.serve)}   trips {d.trips}\n") +
                                $"idle {d.idle_h:0.00} h";
            }
            var s = lane.Summary;
            // a replay carries its summary from the start; only show it once the run has played out
            if (w.Mode == "REPLAY" && w.ReplayFraction(0) < 0.995f) s = null;
            summaryLbl.parent.style.display = s != null ? DisplayStyle.Flex : DisplayStyle.None;
            if (s != null)
            {
                summaryLbl.text = $"run complete: J {s.J:N0} MXN   T {s.T_h:0.00} h   idle {s.W_idle_h:0.00} h   collisions {s.N_collision}" +
                                  (w.Lanes.Count > 1 && w.Lanes[1]?.Summary != null ? $"\nlane 2: J {w.Lanes[1].Summary.J:N0} MXN   idle {w.Lanes[1].Summary.W_idle_h:0.00} h" : "");
            }
        }
    }
}
