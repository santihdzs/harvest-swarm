// scripted stills and clip frames for the paper and slides:
//   -replay run.json -shots out_dir            stills from every camera mode
//   -replay run.json -clip out_dir -frames 600  png sequence at 30 fps
using System;
using System.Collections;
using System.IO;
using UnityEngine;

namespace HarvestSwarm
{
    public class Capture : MonoBehaviour
    {
        string shots, clip, cinematic;
        int frames = 450;

        public static void MaybeStart(World w)
        {
            var args = Environment.GetCommandLineArgs();
            string s = null, c = null, k = null;
            int n = 450;
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i] == "-shots") s = args[i + 1];
                if (args[i] == "-clip") c = args[i + 1];
                if (args[i] == "-cinematic") k = args[i + 1];
                if (args[i] == "-frames") int.TryParse(args[i + 1], out n);
            }
            if (s == null && c == null && k == null) return;
            var cap = w.gameObject.AddComponent<Capture>();
            cap.shots = s; cap.clip = c; cap.frames = n; cap.cinematic = k;
        }

        IEnumerator Start()
        {
            Screen.SetResolution(1920, 1080, FullScreenMode.Windowed);
            var w = World.Instance;
            while (w.Lanes.Count == 0 || w.Lanes[0] == null) yield return null;
            yield return new WaitForSecondsRealtime(1.0f);
            if (shots != null) yield return Shots(w);
            if (clip != null) yield return Clip(w);
            if (cinematic != null) yield return Cinematic(w);
            Application.Quit();
        }

        IEnumerator Shot(string name)
        {
            yield return new WaitForSecondsRealtime(1.6f);
            ScreenCapture.CaptureScreenshot(Path.Combine(shots, name + ".png"), 1);
            yield return new WaitForSecondsRealtime(0.4f);
        }

        IEnumerator Shots(World w)
        {
            Directory.CreateDirectory(shots);
            w.Paused = true;
            w.Seek(0.04f);
            w.Rig.SetMode(CameraRig.ModeKind.Orbit);
            yield return Shot("01_orbit_start");
            w.Seek(0.42f);
            yield return Shot("02_orbit_mid");
            w.Rig.SetMode(CameraRig.ModeKind.Top);
            yield return Shot("03_top_grid");
            w.Hud.SetHeat(true);
            yield return Shot("04_top_heatmap");
            w.Hud.SetHeat(false);
            w.Rig.SetMode(CameraRig.ModeKind.Iso);
            yield return Shot("05_iso");
            w.Rig.SetMode(CameraRig.ModeKind.Follow);
            yield return Shot("06_follow");
            w.Seek(0.75f);
            w.Rig.SetMode(CameraRig.ModeKind.Orbit);
            yield return Shot("07_orbit_late");
            w.Seek(0.999f);
            w.Rig.SetMode(CameraRig.ModeKind.Top);
            w.Hud.SetHeat(true);
            yield return Shot("08_final_heatmap");
            w.Hud.SetHeat(false);
        }

        int frame;

        IEnumerator Record(int count)
        {
            for (int i = 0; i < count; i++)
            {
                yield return new WaitForEndOfFrame();
                var tex = ScreenCapture.CaptureScreenshotAsTexture();
                File.WriteAllBytes(Path.Combine(cinematic, $"f{frame++:0000}.jpg"), tex.EncodeToJPG(92));
                Destroy(tex);
            }
        }

        // scripted demo: establishing orbit, a combine unloading on the go, a cart
        // hauling to the silo and back, a fast isometric pass, the compaction heatmap
        IEnumerator Cinematic(World w)
        {
            Directory.CreateDirectory(cinematic);
            w.Hud.SetGrid(false);
            w.Paused = false;
            Time.captureFramerate = 30;

            w.Seek(0.10f);
            w.Speed = 4;
            w.Rig.Drift = 4f;
            w.Rig.SetMode(CameraRig.ModeKind.Orbit);
            yield return Record(150);

            w.Rig.Drift = 0f;
            w.Rig.Followed = w.Find(w.Lanes[0].Field, "H0");
            w.Rig.SetMode(CameraRig.ModeKind.Follow);
            yield return Record(200);

            float trip = w.FindPhase("C0", "out", w.ReplayFraction());
            w.Seek(Mathf.Max(w.ReplayFraction(), trip - 0.012f));
            w.Rig.Followed = w.Find(w.Lanes[0].Field, "C0");
            w.Rig.SetMode(CameraRig.ModeKind.Follow);
            yield return Record(330);

            w.Speed = 16;
            w.Rig.SetMode(CameraRig.ModeKind.Iso);
            yield return Record(170);

            w.Rig.SetMode(CameraRig.ModeKind.Top);
            w.Hud.SetHeat(true);
            yield return Record(150);
            Time.captureFramerate = 0;
        }

        IEnumerator Clip(World w)
        {
            Directory.CreateDirectory(clip);
            w.Seek(0.1f);
            w.Rig.SetMode(CameraRig.ModeKind.Orbit);
            w.Speed = 4;
            w.Paused = false;
            yield return new WaitForSecondsRealtime(1.5f);
            Time.captureFramerate = 30;
            for (int i = 0; i < frames; i++)
            {
                if (i == frames / 3) w.Rig.SetMode(CameraRig.ModeKind.Follow);
                if (i == 2 * frames / 3) w.Rig.SetMode(CameraRig.ModeKind.Iso);
                w.Rig.Drift = 6f;
                ScreenCapture.CaptureScreenshot(Path.Combine(clip, $"f{i:0000}.png"));
                yield return null;
            }
            Time.captureFramerate = 0;
        }
    }
}
