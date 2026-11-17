// wire contract with the python bridge, schema 1.2.0 (docs/interface-contract.md).
// every message is an envelope {v, type, seq, crc, body} where crc is the crc32
// of the exact utf-8 bytes of the body string.
using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace HarvestSwarm
{
    public static class Schema
    {
        public const string Version = "1.2.0";
    }

    [Serializable] public class Envelope { public string v; public string type; public long seq; public long crc; public string body; }

    [Serializable] public class ZoneDto { public int r0; public int r1; }
    [Serializable] public class AgentMeta { public string id; public string cls; public float cap; }

    [Serializable]
    public class FieldHeader
    {
        public string v, type, name, policy;
        public int rows, cols, gate, lane;
        public float cell_m, road_m, dt_s, start_hour;
        public int[] kinds;
        public float[] yield_kg;
        public ZoneDto[] zones;
        public string[] kind_names;
        public AgentMeta[] agents;
    }

    [Serializable]
    public class AgentDto
    {
        public string id, cls, state, intent, task, serve, server, phase;
        public int cell, row, col, heading, target, trips;
        public float load, cap, fuel, fuel_cap, idle_h, progress;
        public bool IsHarvester => cls == "CombineHarvester";
        public bool OnGrid => cell >= 0;
    }

    [Serializable] public class CellDto { public int i; public int k; public int p; public bool t; }

    [Serializable]
    public class MetricsDto
    {
        public float J, J_time, J_distance, J_collision, J_idle, J_fuel, J_soil, J_labour, J_crop;
        public float coverage, delivered_t, idle_h, fuel_l;
        public int collisions, double_passes;
    }

    [Serializable]
    public class FrameDto
    {
        public string v, type;
        public int seq, tick, lane, tps;
        public float sim_s, hour;
        public bool night;
        public AgentDto[] agents;
        public CellDto[] cells;
        public MetricsDto metrics;
        public bool HasMetrics => metrics != null && (metrics.J != 0 || metrics.coverage != 0);
    }

    [Serializable]
    public class SummaryDto
    {
        public int lane, harvesters, carts, loads, decisions;
        public string policy, field;
        public float J, T_h, W_idle_h, E_fuel_l, D_km, labour_mxn, coverage;
        public int N_collision, N_double;
        public bool completed;
    }

    [Serializable] public class HelloDto { public string schema; public string[] policies; public int[] speeds; }
    [Serializable] public class ErrorDto { public string reason; }

    [Serializable]
    public class ReplayDto
    {
        public string v, type;
        public FieldHeader field;
        public FrameDto[] frames;
        public SummaryDto summary;
    }

    [Serializable]
    public class StartParams
    {
        public string family = "";
        public int rows = 30, cols = 50, harvesters = 2, carts = 2, obstacle_pct = 3;
        public string silo_side = "west";
        public int silo_road_m = 1500, fuel_tank_l = 950, harvester_tank_l = 10600, cart_capacity_l = 38763, seed = 0;
        public string policy = "auction", policy_b = "nearest";
        public bool split;
        public float start_hour = 8f;
    }

    [Serializable] public class ControlParams { public int speed = 1; public bool paused; }

    public static class Crc32
    {
        static readonly uint[] Table = Build();

        static uint[] Build()
        {
            var t = new uint[256];
            for (uint i = 0; i < 256; i++)
            {
                uint c = i;
                for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1;
                t[i] = c;
            }
            return t;
        }

        public static uint Of(string s)
        {
            uint c = 0xFFFFFFFFu;
            foreach (byte b in Encoding.UTF8.GetBytes(s)) c = Table[(c ^ b) & 0xFF] ^ (c >> 8);
            return c ^ 0xFFFFFFFFu;
        }
    }

    public static class Wire
    {
        public static string Seal(string type, long seq, string body)
        {
            var sb = new StringBuilder();
            sb.Append("{\"v\":\"").Append(Schema.Version).Append("\",\"type\":\"").Append(type)
              .Append("\",\"seq\":").Append(seq).Append(",\"crc\":").Append(Crc32.Of(body))
              .Append(",\"body\":").Append(Quote(body)).Append('}');
            return sb.ToString();
        }

        public static bool TryOpen(string text, out Envelope env)
        {
            env = null;
            try { env = JsonUtility.FromJson<Envelope>(text); }
            catch (Exception) { return false; }
            return env != null && env.v == Schema.Version && env.body != null && (uint)env.crc == Crc32.Of(env.body);
        }

        static string Quote(string s)
        {
            var sb = new StringBuilder("\"");
            foreach (char ch in s)
            {
                switch (ch)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (ch < 0x20) sb.Append("\\u").Append(((int)ch).ToString("x4"));
                        else sb.Append(ch);
                        break;
                }
            }
            return sb.Append('"').ToString();
        }
    }
}
