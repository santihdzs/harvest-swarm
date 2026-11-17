"""strategic supervisor: the slow layer above dispatch.

every `period` ticks (15 sim-minutes) and on breakdowns the supervisor reads a
compact telemetry summary and may issue one directive from a narrow, typed
tool api:

    reassign_zone {from, to, fraction}  move the tail of one combine's route to another
    set_policy    {name}                switch the cart dispatch policy
    add_cart      {}                    call a standby cart from the yard (budget checked)
    noop          {}

every directive is validated against bounds, budget and the fleet state
before it touches the simulation, and is logged as an AccountabilityRecord
(actor, rationale, raw reply checksum). the fast loop (shield, motion,
dispatch) never waits on the supervisor.

modes:
    rule   the classical baseline: reallocate on breakdown, call a standby cart
           when the projected finish misses the weather deadline
    llm    an openclaw agent inside a nemoclaw/openshell sandbox decides. if the
           sandbox is unreachable, the call times out or the reply fails
           validation, the rule supervisor decides and the fallback is logged
    none   no strategic layer
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import zlib

import numpy as np

from ..decision.dispatch import make_policy
from ..decision.paths import astar
from ..sim.agents import OFF_GRID, GrainCartTractor, Operator, State
from ..telemetry.metrics import j_terms

TOOLS = {
    "reassign_zone": {"from": "harvester id", "to": "harvester id", "fraction": "0.1 - 1.0 of the remaining route"},
    "set_policy": {"name": "nearest | fullest | earliest_fill | auction"},
    "add_cart": {},
    "noop": {},
}
POLICIES = ["nearest", "fullest", "earliest_fill", "auction"]


def summary(sim) -> dict:
    """the supervisor's observation: small, numeric, no raw grid."""
    p = sim.p
    hs = []
    for h in sim.harvesters:
        rem = sim.remaining_grain(h)
        hs.append({"id": h.id, "state": h.state.value, "fill": round(h.load_kg / h.capacity_kg, 2),
                   "remaining_t": round(rem / 1000, 1), "broken_h_left": round(p.hours(h.timer), 2) if h.state == State.BROKEN else 0.0,
                   "route_left_cells": h.remaining_route()})
    cs = [{"id": c.id, "task": c.task, "fill": round(c.load_kg / c.capacity_kg, 2), "on_grid": c.on_grid} for c in sim.carts]
    left = sum(sim.remaining_grain(h) for h in sim.harvesters)
    t = j_terms(sim)
    d = sim.cfg["disruption"].get("weather_deadline_h")
    return {"hour": round(sim.hour_of_day(), 2), "elapsed_h": round(p.hours(sim.t), 2),
            "coverage": round(1 - sim.field.crop_remaining() / max(1, sim.n_crop0), 3),
            "grain_left_t": round(left / 1000, 1), "harvesters": hs, "carts": cs,
            "policy": sim.policy_name, "idle_h_so_far": round(p.hours(sum(h.idle_ticks for h in sim.harvesters)), 2),
            "J_so_far_mxn": round(t["J"] - t["crop"], 0),
            "deadline_h_left": None if d is None else round(float(d) - p.hours(sim.t), 2),
            "projected_finish_h": round(projected_finish_h(sim), 2),
            "standby_carts": sim.standby, "budget_left_usd": budget_left(sim)}


def projected_finish_h(sim) -> float:
    """hours to finish if every working combine keeps its average pace."""
    p = sim.p
    pace = []
    for h in sim.harvesters:
        if h.state not in (State.BROKEN, State.DONE) and sim.t > 0:
            pace.append(h.harvested_kg / sim.t)
    rate = sum(pace) if pace else 0.0
    left = sum(sim.remaining_grain(h) for h in sim.harvesters)
    return p.hours(left / rate) if rate > 0 else 99.0


def budget_left(sim) -> float:
    fleet = sim.cfg["fleet"]
    budget = float(fleet.get("budget_usd", 1e12))
    m = sim.cfg["machines"]
    used = len(sim.harvesters) * m["harvester"]["price_usd"] + len(sim.carts) * m["cart"]["price_usd"]
    return float(budget - used)


def validate(sim, d: dict) -> tuple[bool, str]:
    kind = d.get("tool")
    if kind not in TOOLS:
        return False, f"unknown tool {kind!r}"
    a = d.get("args") or {}
    ids = {h.id: h for h in sim.harvesters}
    if kind == "reassign_zone":
        src, dst = ids.get(a.get("from")), ids.get(a.get("to"))
        frac = a.get("fraction", 0.5)
        try:
            frac = float(frac)
            a["fraction"] = frac
        except (TypeError, ValueError):
            return False, "fraction must be a number"
        if src is None or dst is None or src is dst:
            return False, "reassign needs two different existing harvesters"
        if not isinstance(frac, (int, float)) or not 0.1 <= frac <= 1.0:
            return False, "fraction must be within [0.1, 1.0]"
        if dst.state in (State.BROKEN, State.DONE):
            return False, "target harvester is unavailable"
        if src.remaining_route() < 4:
            return False, "nothing left to reassign"
    if kind == "set_policy" and a.get("name") not in POLICIES:
        return False, "policy not in the allowed set"
    if kind == "add_cart":
        if sim.standby <= 0:
            return False, "no standby cart left"
        if budget_left(sim) < sim.cfg["machines"]["cart"]["price_usd"]:
            return False, "machinery budget exceeded"
    return True, "ok"


def apply(sim, d: dict, holder: dict) -> None:
    kind, a = d["tool"], d.get("args") or {}
    if kind == "reassign_zone":
        src = next(h for h in sim.harvesters if h.id == a["from"])
        dst = next(h for h in sim.harvesters if h.id == a["to"])
        rest = src.route[src.route_i:]
        k = int(len(rest) * (1 - float(a.get("fraction", 0.5))))
        tail = rest[k:]
        src.route = src.route[:src.route_i + k]
        end = dst.route[-1] if dst.route else dst.pos
        link = astar(sim.field, end, tail[0]) if tail else None
        if tail and link:
            dst.route = dst.route + link[1:-1] + tail
        elif tail:
            src.route = src.route + tail          # unreachable: give it back
    elif kind == "set_policy":
        holder["policy"] = make_policy(a["name"], sim.cfg)
        sim.policy_name = f"{a['name']}+supervisor"
    elif kind == "add_cart":
        sim.standby -= 1
        p = sim.p
        c = GrainCartTractor(id=f"C{len(sim.carts)}", pos=OFF_GRID, capacity_kg=p.cart.capacity_kg,
                             fuel_l=p.cart.fuel_tank_l, fuel_tank_l=p.cart.fuel_tank_l)
        c.operators.append(Operator(sim.t))
        c.state, c.off_phase, c.task = State.ROAD, "back", "idle"
        c.timer = p.ticks(float(sim.cfg["fleet"].get("standby_call_min", 20)) * 60)
        c.joined_tick = sim.t
        sim.carts.append(c)
        sim.agents.append(c)
        sim.by_id[c.id] = c


def rule_decide(sim, s: dict) -> dict:
    """classical strategic baseline."""
    broken = [h for h in s["harvesters"] if h["state"] == "BROKEN" and h["broken_h_left"] > 0.5 and h["route_left_cells"] > 10]
    if broken:
        b = max(broken, key=lambda h: h["remaining_t"])
        ok = [h for h in s["harvesters"] if h["state"] not in ("BROKEN", "DONE") and h["id"] != b["id"]]
        if ok:
            to = min(ok, key=lambda h: h["remaining_t"])
            return {"tool": "reassign_zone", "args": {"from": b["id"], "to": to["id"], "fraction": 0.6},
                    "why": f"{b['id']} is down for {b['broken_h_left']} h; move most of its zone to the least loaded combine"}
    if s["deadline_h_left"] is not None and s["projected_finish_h"] > s["deadline_h_left"] and s["standby_carts"] > 0:
        return {"tool": "add_cart", "args": {}, "why": "projected finish misses the weather window"}
    if s["idle_h_so_far"] > 0.25 * max(0.5, s["elapsed_h"]) * len(s["harvesters"]) and s["standby_carts"] > 0:
        return {"tool": "add_cart", "args": {}, "why": "combines idle more than a quarter of the time waiting for carts"}
    return {"tool": "noop", "args": {}, "why": "plan on track"}


PROMPT = """You are the harvest supervisor for a wheat field in Sonora. Fast control (collision avoidance,
paths, cart dispatch) is automatic; you only make strategic decisions every 15 minutes.
Choose exactly ONE tool and reply with ONLY a JSON object:
{{"tool": "<name>", "args": {{...}}, "why": "<one sentence>"}}
Tools (argument types are strict):
- reassign_zone: move the last part of one combine's remaining route to another combine.
  args: {{"from": one of {hids}, "to": a different one of {hids}, "fraction": number between 0.1 and 1.0}}
  example: {{"tool": "reassign_zone", "args": {{"from": "{h0}", "to": "{h1}", "fraction": 0.5}}, "why": "..."}}
- set_policy: change how carts are dispatched. args: {{"name": one of {policies}}}
- add_cart: call one standby grain cart (arrives in about 20 minutes). args: {{}}
- noop: change nothing. args: {{}}
Only combines (ids starting with H) harvest; carts (ids starting with C) only haul grain.
Goal: minimise total cost J in MXN (machine time, combine idle time, fuel, labour, soil compaction,
lost crop) and finish before the weather deadline if there is one. Never exceed the budget.
Current telemetry: {state}"""


def parse_reply(text: str) -> dict | None:
    """pull the first json object with a 'tool' key out of an agent reply."""
    try:
        obj = json.loads(text)
        payloads = obj.get("payloads") if isinstance(obj, dict) else None
        if payloads:
            text = " ".join(str(p.get("text", p)) if isinstance(p, dict) else str(p) for p in payloads)
        elif isinstance(obj, dict) and "tool" in obj:
            return obj
    except (json.JSONDecodeError, AttributeError):
        pass
    depth, start = 0, -1
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start:i + 1])
                    if isinstance(obj, dict) and "tool" in obj:
                        return obj
                except json.JSONDecodeError:
                    continue
    return None


class NemoClawAgent:
    """one scripted turn of an openclaw agent inside a nemoclaw sandbox."""

    def __init__(self, sandbox: str | None = None, timeout_s: int = 90):
        self.sandbox = sandbox or os.environ.get("NEMOCLAW_SANDBOX_NAME", "harvest-supervisor")
        self.timeout = timeout_s
        self.binary = shutil.which("nemoclaw")

    def available(self) -> bool:
        return self.binary is not None

    def ask(self, prompt: str) -> tuple[str, float]:
        t0 = time.perf_counter()
        out = subprocess.run([self.binary, self.sandbox, "agent", "--agent", "main", "--json",
                              "--timeout", str(self.timeout), "--message-file", "-"],
                             input=prompt, capture_output=True, text=True, timeout=self.timeout + 15)
        if out.returncode != 0:
            raise RuntimeError(f"nemoclaw exit {out.returncode}: {out.stderr[-300:]}")
        return out.stdout, time.perf_counter() - t0


class LocalLLMAgent:
    """development harness: the same prompt, parser and validator against a local
    ollama model, without the openshell sandbox. not the bonus integration; it
    measures what an llm supervisor changes while the sandbox is not set up."""

    def __init__(self, model: str | None = None, url: str = "http://127.0.0.1:11434/api/chat", timeout_s: int = 120):
        self.model = model or os.environ.get("SUPERVISOR_MODEL", "qwen2.5:7b-instruct")
        self.url = url
        self.timeout = timeout_s

    def available(self) -> bool:
        import urllib.request
        try:
            with urllib.request.urlopen(self.url.replace("/api/chat", "/api/tags"), timeout=3) as r:
                return self.model in r.read().decode()
        except Exception:
            return False

    def ask(self, prompt: str) -> tuple[str, float]:
        import urllib.request
        body = json.dumps({"model": self.model, "messages": [{"role": "user", "content": prompt}], "stream": False,
                           "format": "json", "options": {"temperature": 0, "seed": 0}}).encode()
        t0 = time.perf_counter()
        req = urllib.request.Request(self.url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            out = json.loads(r.read().decode())
        return out["message"]["content"], time.perf_counter() - t0


class Supervisor:
    def __init__(self, sim, mode: str = "rule", period_min: float = 15.0, agent=None):
        self.sim = sim
        self.mode = mode
        self.period = sim.p.ticks(period_min * 60)
        self.next_at = self.period
        self.agent = agent
        if mode in ("llm", "auto") and self.agent is None:
            self.agent = NemoClawAgent()
        if mode == "llm_local" and self.agent is None:
            self.agent = LocalLLMAgent()
        self.log: list[dict] = []
        self.seen_broken: set[str] = set()
        sim.standby = int(sim.cfg["fleet"].get("standby_carts", 0))

    def due(self) -> bool:
        broken = {h.id for h in self.sim.harvesters if h.state == State.BROKEN}
        fresh = broken - self.seen_broken
        self.seen_broken |= broken
        return bool(fresh) or self.sim.t >= self.next_at

    def decide(self, holder: dict) -> None:
        sim = self.sim
        s = summary(sim)
        source, latency, raw = "rule", 0.0, ""
        d = None
        if self.mode in ("llm", "auto", "llm_local") and self.agent is not None and self.agent.available():
            hids = [h.id for h in sim.harvesters]
            prompt = PROMPT.format(hids=json.dumps(hids), h0=hids[0], h1=hids[-1], policies=json.dumps(POLICIES),
                                   state=json.dumps(s))
            try:
                raw, latency = self.agent.ask(prompt)
                d = parse_reply(raw)
                source = ("llm" if self.mode != "llm_local" else "llm_local") if d else "fallback:unparseable"
            except Exception as e:                       # sandbox down, timeout, policy denial
                source = f"fallback:{type(e).__name__}"
        elif self.mode in ("llm", "auto", "llm_local"):
            source = "fallback:no_nemoclaw" if self.mode != "llm_local" else "fallback:no_local_llm"
        if d is None:
            d = rule_decide(sim, s)
        ok, why = validate(sim, d)
        if not ok and source in ("llm", "llm_local"):
            # documented contract: an invalid llm directive is logged, then the rule supervisor decides
            self.log.append({"tick": sim.t, "hour": s["hour"], "source": source, "directive": d, "valid": False,
                             "reason": why, "latency_s": round(latency, 3), "reply_crc": zlib.crc32(raw.encode()) & 0xFFFFFFFF})
            sim._account(f"supervisor:{source}", "fleet", "directive", f"{d['tool']} rejected", why)
            source, latency = "fallback:invalid", 0.0
            d = rule_decide(sim, s)
            ok, why = validate(sim, d)
        if ok and d["tool"] != "noop":
            apply(sim, d, holder)
        rec = {"tick": sim.t, "hour": s["hour"], "source": source, "directive": d, "valid": ok,
               "reason": why, "latency_s": round(latency, 3),
               "reply_crc": zlib.crc32(raw.encode()) & 0xFFFFFFFF if raw else None}
        self.log.append(rec)
        sim._account(f"supervisor:{source}", "fleet", "directive", f"{d['tool']} {json.dumps(d.get('args', {}))}",
                     d.get("why", "") + ("" if ok else f" | rejected: {why}"))
        self.next_at = sim.t + self.period

    def advance(self, policy, ticks: int) -> None:
        sim = self.sim
        holder = {"policy": policy}
        end = min(sim.t + ticks, sim.p.max_ticks)
        while not sim.done and sim.t < end:
            if self.mode != "none" and self.due():
                self.decide(holder)
            c = sim.next_decision()
            if c is not None:
                pol = holder["policy"]
                sim.apply(c, pol.decide(sim, c), getattr(pol, "name", "policy"))
                continue
            sim.step()


def run_supervised(sim, policy, mode: str) -> dict:
    from ..telemetry.metrics import summarize
    sim.policy_name = f"{getattr(policy, 'name', 'policy')}+{mode}"
    sup = Supervisor(sim, mode=mode)
    sup.advance(policy, sim.p.max_ticks)
    res = summarize(sim)
    res["directives"] = sum(1 for r in sup.log if r["directive"]["tool"] != "noop" and r["valid"])
    res["supervisor_calls"] = len(sup.log)
    res["llm_calls"] = sum(1 for r in sup.log if r["source"] in ("llm", "llm_local"))
    res["invalid_directives"] = sum(1 for r in sup.log if not r["valid"])
    res["llm_directives_applied"] = sum(1 for r in sup.log if r["source"] in ("llm", "llm_local") and r["valid"]
                                        and r["directive"]["tool"] != "noop")
    res["fallbacks"] = sum(1 for r in sup.log if r["source"].startswith("fallback"))
    res["mean_latency_s"] = float(np.mean([r["latency_s"] for r in sup.log])) if sup.log else 0.0
    sim.supervisor_log = sup.log
    return res
