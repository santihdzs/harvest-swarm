"""the live bridge speaks the documented contract: crc envelopes, start, control, frames."""
import asyncio
import json
import zlib

import pytest
import websockets

from harvest_swarm.bridge.server import _serve, envelope, open_envelope


def seal(kind, seq, body):
    raw = json.dumps(body)
    return json.dumps({"v": "1.2.0", "type": kind, "seq": seq, "crc": zlib.crc32(raw.encode()) & 0xFFFFFFFF, "body": raw})


def test_envelope_roundtrip_and_tamper():
    kind, body = open_envelope(envelope("frame", 3, {"tick": 7}))
    assert kind == "frame" and body["tick"] == 7
    env = json.loads(envelope("frame", 3, {"tick": 7}))
    env["body"] = env["body"].replace("7", "8")
    with pytest.raises(ValueError):
        open_envelope(json.dumps(env))


def test_live_session():
    async def scenario():
        server = asyncio.create_task(_serve("127.0.0.1", 8799))
        await asyncio.sleep(0.5)
        got = {}
        async with websockets.connect("ws://127.0.0.1:8799", max_size=2 ** 24) as ws:
            hello = json.loads(await ws.recv())
            got["hello"] = open_envelope(json.dumps(hello))[0]
            await ws.send(seal("start", 0, {"rows": 12, "cols": 16, "harvesters": 1, "carts": 1, "seed": 1,
                                            "policy": "auction", "obstacle_pct": 2, "silo_road_m": 500}))
            await ws.send(seal("control", 1, {"speed": 16, "paused": False}))
            await ws.send("{not json")
            frames = 0
            while frames < 5:
                kind, body = open_envelope(await ws.recv())
                got.setdefault(kind, body)
                frames += kind == "frame"
        server.cancel()
        return got

    got = asyncio.run(scenario())
    assert got["hello"] == "hello"
    assert got["field"]["rows"] == 12 and got["field"]["cols"] == 16
    assert got["frame"]["agents"] and "metrics" in got["frame"]
    assert "error" in got                     # the corrupt message is reported, not fatal
