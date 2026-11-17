"""live websocket bridge: python simulates, unity renders and controls.

wire format (docs/interface-contract.md): every message is an envelope
    {"v": schema, "type": t, "seq": n, "crc": crc32(body), "body": "<json>"}
crc32 is taken over the exact utf-8 bytes of the body string, so both sides
verify integrity without re-serialising. a bad crc or a sequence gap marks the
message as lost: the server ignores the command and replies with an error,
unity holds the last pose and shows the agent as stale.
"""
from __future__ import annotations

import asyncio
import json
import zlib

import websockets

from ..config import deep_merge, load_config
from ..decision.dispatch import make_policy
from ..sim.engine import Simulation
from ..telemetry.frames import field_header, frame
from ..telemetry.schema import SCHEMA_VERSION

SPEEDS = {0: 0, 1: 5, 4: 20, 16: 80}      # ticks per second at each ui speed
FPS = 20
POLICIES = ["nearest", "fullest", "earliest_fill", "auction", "learned", "gphh", "selection_hh", "supervisor"]


def envelope(kind: str, seq: int, body: dict) -> str:
    raw = json.dumps(body, separators=(",", ":"), default=float)
    return json.dumps({"v": SCHEMA_VERSION, "type": kind, "seq": seq,
                       "crc": zlib.crc32(raw.encode()) & 0xFFFFFFFF, "body": raw})


def open_envelope(text: str) -> tuple[str, dict]:
    env = json.loads(text)
    raw = env["body"]
    if env.get("v") != SCHEMA_VERSION or (zlib.crc32(raw.encode()) & 0xFFFFFFFF) != int(env["crc"]):
        raise ValueError("crc or version mismatch")
    return env["type"], json.loads(raw)


def scenario_config(p: dict) -> dict:
    """map the unity parameter panel onto a config. only whitelisted keys pass."""
    base = load_config(p.get("family", "base.yaml") if p.get("family") else "base.yaml")
    f, over = {}, {}
    for k in ("rows", "cols", "silo_road_m"):
        if k in p:
            f[k] = int(p[k])
    if "obstacle_pct" in p:
        f["obstacle_frac"] = max(0, min(30, int(p["obstacle_pct"]))) / 100
    if "silo_side" in p:
        f["silo_side"] = str(p["silo_side"])
    if f:
        over["field"] = f
    fleet = {k: max(1, min(8, int(p[k]))) for k in ("harvesters", "carts") if k in p}
    if fleet:
        over["fleet"] = fleet
    mach = {}
    if "harvester_tank_l" in p:
        mach.setdefault("harvester", {})["tank_l"] = int(p["harvester_tank_l"])
    if "cart_capacity_l" in p:
        mach.setdefault("cart", {})["capacity_l"] = int(p["cart_capacity_l"])
    if "fuel_tank_l" in p:
        mach.setdefault("harvester", {})["fuel_tank_l"] = int(p["fuel_tank_l"])
    if mach:
        over["machines"] = mach
    if "start_hour" in p:
        over["sim"] = {"start_hour": float(p["start_hour"])}
    return deep_merge(base, over)


class Lane:
    def __init__(self, cfg: dict, seed: int, policy: str, lane: int):
        self.lane = lane
        self.sim = Simulation(cfg, seed=seed)
        self.sim.stream = True
        self.supervisor = None
        if policy == "supervisor":
            from ..supervisor.runner import Supervisor
            self.policy = make_policy("auction", cfg)
            self.supervisor = Supervisor(self.sim, mode="auto")
        else:
            self.policy = make_policy(policy, cfg)
        self.sim.policy_name = policy

    def advance(self, n: int) -> None:
        if self.supervisor:
            self.supervisor.advance(self.policy, n)
        else:
            self.sim.advance(self.policy, n)


class Session:
    def __init__(self, ws):
        self.ws = ws
        self.seq = 0
        self.speed = 1
        self.paused = False
        self.lanes: list[Lane] = []
        self.last_in = -1

    async def send(self, kind: str, body: dict) -> None:
        await self.ws.send(envelope(kind, self.seq, body))
        self.seq += 1

    async def start(self, p: dict) -> None:
        cfg = scenario_config(p)
        seed = int(p.get("seed", 0))
        names = [p.get("policy", "auction")]
        if p.get("split"):
            names.append(p.get("policy_b", "nearest"))
        self.lanes = [Lane(cfg, seed, n, i) for i, n in enumerate(names)]
        for ln in self.lanes:
            body = field_header(ln.sim)
            body["lane"] = ln.lane
            await self.send("field", body)

    async def handle(self, text: str) -> None:
        try:
            kind, body = open_envelope(text)
        except (ValueError, KeyError, json.JSONDecodeError) as e:
            await self.send("error", {"reason": f"lost or corrupt message: {e}"})
            return
        env_seq = json.loads(text).get("seq", -1)
        if self.last_in >= 0 and env_seq != self.last_in + 1:
            await self.send("error", {"reason": f"sequence gap {self.last_in} -> {env_seq}"})
        self.last_in = env_seq
        if kind == "start":
            await self.start(body)
        elif kind == "control":
            self.speed = int(body.get("speed", self.speed))
            self.paused = bool(body.get("paused", self.paused))
        elif kind == "ping":
            await self.send("pong", {})
        await self.send("ack", {"of": kind, "speed": self.speed, "paused": self.paused})

    async def ticker(self) -> None:
        carry = 0.0
        while True:
            await asyncio.sleep(1 / FPS)
            if not self.lanes or self.paused:
                continue
            tps = SPEEDS.get(self.speed, 5)
            carry += tps / FPS
            n = int(carry)
            if n == 0:
                continue
            carry -= n
            for ln in self.lanes:
                if ln.sim.done:
                    continue
                ln.advance(n)
                body = frame(ln.sim, ln.sim.cell_events, True)
                ln.sim.cell_events = []
                body["lane"] = ln.lane
                body["tps"] = tps
                await self.send("frame", body)
                if ln.sim.done:
                    from ..telemetry.metrics import summarize
                    s = summarize(ln.sim)
                    await self.send("summary", {"lane": ln.lane, **{k: v for k, v in s.items()
                                                                    if isinstance(v, (int, float, str))}})


async def _serve(host: str, port: int) -> None:
    async def handler(ws):
        sess = Session(ws)
        await sess.send("hello", {"schema": SCHEMA_VERSION, "policies": POLICIES, "speeds": list(SPEEDS)})
        tick = asyncio.create_task(sess.ticker())
        try:
            async for text in ws:
                await sess.handle(text)
        except websockets.ConnectionClosed:
            pass                                  # client left without a close frame
        finally:
            tick.cancel()

    async with websockets.serve(handler, host, port, max_size=2 ** 24):
        print(f"harvest-swarm bridge on ws://{host}:{port} (schema {SCHEMA_VERSION})", flush=True)
        await asyncio.Future()


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    asyncio.run(_serve(host, port))
