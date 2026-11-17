// websocket client to the python bridge. receives on a background task and hands
// verified envelopes to the main thread through a queue. a corrupt envelope or a
// sequence gap counts as a lost message: it is dropped and the view holds the
// last known pose until fresh frames arrive.
using System;
using System.Collections.Concurrent;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

namespace HarvestSwarm
{
    public class SimClient : IDisposable
    {
        public enum Status { Connecting, Live, Offline }

        public Status State { get; private set; } = Status.Connecting;
        public int Lost { get; private set; }
        public readonly ConcurrentQueue<Envelope> Inbox = new ConcurrentQueue<Envelope>();

        ClientWebSocket ws;
        CancellationTokenSource cts;
        long sendSeq;
        long lastSeq = -1;
        int badCount;

        public async void Connect(string url, float timeoutS)
        {
            cts = new CancellationTokenSource();
            ws = new ClientWebSocket();
            try
            {
                var connect = ws.ConnectAsync(new Uri(url), cts.Token);
                if (await Task.WhenAny(connect, Task.Delay((int)(timeoutS * 1000))) != connect || ws.State != WebSocketState.Open)
                {
                    State = Status.Offline;
                    return;
                }
                State = Status.Live;
                _ = Task.Run(ReceiveLoop);
            }
            catch (Exception)
            {
                State = Status.Offline;
            }
        }

        async Task ReceiveLoop()
        {
            var buf = new byte[1 << 16];
            var sb = new StringBuilder();
            try
            {
                while (ws.State == WebSocketState.Open && !cts.IsCancellationRequested)
                {
                    var res = await ws.ReceiveAsync(new ArraySegment<byte>(buf), cts.Token);
                    if (res.MessageType == WebSocketMessageType.Close) break;
                    sb.Append(Encoding.UTF8.GetString(buf, 0, res.Count));
                    if (!res.EndOfMessage) continue;
                    var text = sb.ToString();
                    sb.Clear();
                    if (Wire.TryOpen(text, out var env))
                    {
                        if (lastSeq >= 0 && env.seq != lastSeq + 1) Lost += (int)Math.Max(0, env.seq - lastSeq - 1);
                        lastSeq = env.seq;
                        Inbox.Enqueue(env);
                    }
                    else
                    {
                        Lost++;
                        badCount++;
                    }
                }
            }
            catch (Exception) { }
            State = Status.Offline;
        }

        public void Send(string type, object body)
        {
            if (ws == null || ws.State != WebSocketState.Open) return;
            var text = Wire.Seal(type, sendSeq++, JsonUtility.ToJson(body));
            var bytes = Encoding.UTF8.GetBytes(text);
            _ = ws.SendAsync(new ArraySegment<byte>(bytes), WebSocketMessageType.Text, true, cts.Token);
        }

        public void Dispose()
        {
            try { cts?.Cancel(); ws?.Dispose(); } catch (Exception) { }
        }
    }
}
