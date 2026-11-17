"""the simulation: state x(t), transition x(t+1) = f(x(t), u(t)) and telemetry.

one tick, in order (docs/model.md, section transition):
  1. timed states advance (refuel, crew change, breakdown, safe hold, road/silo)
  2. harvesters propose a move along their coverage route; shield phase a
  3. carts propose a move from their task; shield phase b
  4. effects: harvest on entry, passes, trampling, distance, fuel, labour
  5. transfers between adjacent serving pairs, delta = min(q_h, Qmax_r - q_r, mu dt)
  6. gate departures and returns, completion check

carts are the decision-making agents. whenever a cart is free, the engine
stops and asks the active policy for an Action (serve h, go to silo, wait).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np

from ..config import Params, derive
from ..decision.coverage import plan_coverage
from ..decision.paths import astar, cost_to_go, hops_along, st_astar
from ..telemetry.schema import AccountabilityRecord, command_message, telemetry_record, verify
from ..world.field import CellKind, Field
from ..world.maps import build_field
from . import labor
from .agents import OFF_GRID, CombineHarvester, GrainCartTractor, Operator, State
from .rules import R_LABOR, joint_move_valid, resolve, transfer_amount

EPS = 1e-6
DEADLOCK_TICKS = 12
TIMED = (State.REFUELING, State.CREW_CHANGE, State.BROKEN, State.SAFE_HOLD)
H_IDLE = (State.FULL, State.BLOCKED, State.UNLOADING, State.FINISHED)


@dataclass(frozen=True)
class Action:
    kind: str                    # serve, silo, wait
    target: str | None = None    # harvester id for serve


class Simulation:
    def __init__(self, cfg: dict, seed: int = 0, *, field: Field | None = None, record: bool = False):
        self.cfg = cfg
        self.p: Params = derive(cfg)
        self.seed = seed
        self.rng = np.random.default_rng([seed, 17])
        self.field = field.copy() if field is not None else build_field(cfg, seed)
        self.record = record
        self.records: list[dict] = []
        self.accountability: list[AccountabilityRecord] = []
        self.seq = 0
        self.t = 0
        self.done = False
        self.policy_name = ""
        self.lab = cfg["labor"]
        self._cap_cache: dict[float, int] = {}
        f, p = self.field, self.p
        self.initial_kg = float(f.yield_kg.sum())
        self.initial_yield = f.yield_kg.copy()
        self.n_crop0 = f.crop_remaining()
        self.frames: list[dict] = []
        self.cell_events: list = []
        self.metrics_every = int(cfg["sim"].get("frame_metrics_every", 10))
        self.standby = 0             # standby carts the supervisor may call in
        self.stream = False          # set by the live bridge: keep cell events, skip logs
        self.request_frac = float(cfg["policy"]["request_frac"])
        self.lookahead = int(cfg["planning"]["follow_lookahead"])
        self.astar_weight = float(cfg["planning"].get("astar_weight", 1.0))

        nh, nc = int(cfg["fleet"]["harvesters"]), int(cfg["fleet"]["carts"])
        routes, self.zones = plan_coverage(f, nh)
        self.harvesters: list[CombineHarvester] = []
        for k, rt in enumerate(routes):
            h = CombineHarvester(id=f"H{k}", pos=rt[0], capacity_kg=p.harvester.capacity_kg,
                                 fuel_l=p.harvester.fuel_tank_l, fuel_tank_l=p.harvester.fuel_tank_l,
                                 route=rt, route_i=1, state=State.TRANSIT)
            h.operators.append(Operator(0))
            self.harvesters.append(h)
        starts = self._cart_starts(nc, {h.pos for h in self.harvesters})
        self.carts: list[GrainCartTractor] = []
        for k in range(nc):
            c = GrainCartTractor(id=f"C{k}", pos=starts[k], capacity_kg=p.cart.capacity_kg,
                                 fuel_l=p.cart.fuel_tank_l, fuel_tank_l=p.cart.fuel_tank_l)
            c.operators.append(Operator(0))
            self.carts.append(c)
        self.agents = [*self.harvesters, *self.carts]
        self.by_id = {a.id: a for a in self.agents}
        self.occ = {a.pos: a.id for a in self.agents}
        for h in self.harvesters:                 # the start cell is cut at t = 0
            self._harvest_cell(h, h.pos)
            f.passes[h.pos] += 1
        self.initial_kind = f.kind.copy()        # layout after the start cells are cut, for replays
        self.plans: dict[str, tuple[int, list[int]]] = {}
        self._travel_cache, self._travel_key = {}, -1
        self.silo_queue: list[str] = []
        self.silo_busy: str | None = None
        self.m = {"collisions": 0, "shield_blocks": 0, "shield_by_rule": {}, "delivered_kg": 0.0,
                  "trampled_kg": 0.0, "downtime_ticks": 0, "cart_idle_ticks": 0, "crew_changes": 0,
                  "refuels": 0, "lost_commands": 0, "completion_tick": None, "decisions": 0,
                  "operator_shifts": []}
        self._schedule_breakdowns()
        self.weather_tick = None
        wd = cfg["disruption"].get("weather_deadline_h")
        if wd:
            self.weather_tick = int(float(wd) * 3600 / p.dt_s)

    # setup helpers

    def _cart_starts(self, n: int, taken: set[int]) -> list[int]:
        f = self.field
        d = f.bfs(f.gate)
        order = np.argsort(np.where(d < 0, 10**9, d), kind="stable")
        pref = [int(i) for i in order if f.kind[i] == CellKind.BARE and int(i) not in taken]
        rest = [int(i) for i in order if d[i] > 0 and f.kind[i] != CellKind.OBSTACLE
                and int(i) not in taken and int(i) not in pref]
        cells = (pref + rest)[:n]
        if len(cells) < n:
            raise ValueError("not enough free cells near the gate for the carts")
        return cells

    def _schedule_breakdowns(self) -> None:
        d = self.cfg["disruption"]
        prob = float(d.get("breakdown_prob", 0.0))
        lo, hi = d.get("breakdown_hours", [1.0, 3.0])
        for h in self.harvesters:
            if self.rng.random() < prob:
                h.breakdown_at = int(self.rng.uniform(0.15, 0.5) * 3600 * 2 / self.p.dt_s)
                h.breakdown_ticks = int(self.rng.uniform(lo, hi) * 3600 / self.p.dt_s)

    def clone(self) -> "Simulation":
        """cheap copy for rollouts: field arrays and agents are copied, routes shared."""
        s = Simulation.__new__(Simulation)
        s.__dict__.update(self.__dict__)
        s.field = self.field.copy()
        s.record = False
        s.records = []
        s.accountability = []
        s.rng = np.random.default_rng(self.rng.integers(1 << 62))
        ag = []
        for a in self.agents:
            b = copy.copy(a)
            b.operators = [copy.copy(o) for o in a.operators]
            if isinstance(b, GrainCartTractor):
                b.path = list(a.path)
            ag.append(b)
        s.agents = ag
        s.harvesters = [a for a in ag if isinstance(a, CombineHarvester)]
        s.carts = [a for a in ag if isinstance(a, GrainCartTractor)]
        s.by_id = {a.id: a for a in ag}
        s.occ = dict(self.occ)
        s.plans = dict(self.plans)
        s.silo_queue = list(self.silo_queue)
        s.m = copy.deepcopy(self.m)
        return s

    # time and labour

    def hour_of_day(self, tick: int | None = None) -> float:
        t = self.t if tick is None else tick
        return (self.p.start_hour + t * self.p.dt_s / 3600.0) % 24.0

    def is_night(self, tick: int | None = None) -> bool:
        h = self.hour_of_day(tick)
        return h >= labor.NIGHT_START or h < labor.NIGHT_END

    def _cap_ticks(self, op: Operator) -> int:
        hstart = round(self.hour_of_day(op.start_tick), 2)
        if hstart not in self._cap_cache:
            self._cap_cache[hstart] = int(labor.legal_cap_h(hstart, self.lab) * 3600 / self.p.dt_s)
        return self._cap_cache[hstart]

    # queries used by policies

    def active_harvesters(self) -> list[CombineHarvester]:
        return [h for h in self.harvesters if h.state != State.DONE]

    def harvest_rate_kg_tick(self, h: CombineHarvester) -> float:
        """expected grain per tick over the next few route cells."""
        k = self.p.harvester.ticks_per_cell_work
        nxt = h.route[h.route_i:h.route_i + 12]
        if not nxt:
            return 0.0
        return float(self.field.yield_kg[nxt].mean()) / k

    def time_to_full(self, h: CombineHarvester) -> float:
        """ticks until the tank is full if nobody unloads it."""
        if h.state in (State.FULL, State.FINISHED) or h.load_kg >= h.capacity_kg - EPS:
            return 0.0
        room = h.capacity_kg - h.load_kg
        f, kw, km = self.field, self.p.harvester.ticks_per_cell_work, self.p.harvester.ticks_per_cell_move
        ticks, i = h.cooldown, h.route_i
        while i < len(h.route):
            c = h.route[i]
            y = f.yield_kg[c] if f.kind[c] == CellKind.CROP else 0.0
            if y > room:
                return float(ticks)
            room -= y
            ticks += kw if y > 0 else km
            i += 1
            if ticks > 4000:
                break
        return float(ticks) if room <= EPS else math.inf

    def remaining_grain(self, h: CombineHarvester) -> float:
        f = self.field
        cells = h.route[h.route_i:]
        if not cells:
            return 0.0
        cells = np.asarray(cells)
        return float(f.yield_kg[cells][f.kind[cells] == CellKind.CROP].sum())

    def travel_ticks(self, src: int, goal: int) -> float:
        """ticks a cart needs from src to goal on its planned (crop-avoiding) route.
        one dijkstra per goal and tick, cached."""
        if src == goal:
            return 0.0
        key = (goal, self.t)
        if self._travel_key != key[1]:
            self._travel_cache, self._travel_key = {}, key[1]
        pred = self._travel_cache.get(goal)
        if pred is None:
            pred = cost_to_go(self.field, goal, self.p.crop_cell_cost, predecessors=True)[1]
            self._travel_cache[goal] = pred
        return float(hops_along(pred, src, goal) * self.p.cart.ticks_per_cell_move)

    def cart_eta(self, c: GrainCartTractor, cell: int) -> float:
        if not c.on_grid:
            base = c.timer + (self._road_ticks() if c.off_phase in ("out", "queue", "unload") else 0)
            return base + self.travel_ticks(self.field.gate, cell)
        return self.travel_ticks(c.pos, cell)

    def silo_cycle_ticks(self, load_kg: float) -> float:
        return 2 * self._road_ticks() + load_kg / self.p.silo_unload_kg_tick

    def _road_ticks(self) -> int:
        return max(1, math.ceil(self.field.road_m * self.p.road_ticks_per_m))

    # decision interface

    def next_decision(self) -> GrainCartTractor | None:
        if not self.active_harvesters():
            for c in self.carts:
                if c.on_grid and c.task in ("idle", "wait") and c.state not in TIMED and c.state != State.DONE:
                    if c.load_kg > EPS:
                        self.apply(c, Action("silo"), "engine")
                    else:                         # empty and nothing left: drive off the field
                        self.occ.pop(c.pos, None)
                        c.pos, c.state, c.task = OFF_GRID, State.DONE, "done"
            return None
        for c in self.carts:
            if c.on_grid and c.task in ("idle", "wait") and c.state not in TIMED and self.t >= c.decide_at:
                return c
        return None

    def candidates(self, c: GrainCartTractor) -> list[Action]:
        acts = [Action("serve", h.id) for h in self.harvesters
                if h.state != State.DONE and h.server is None and h.pos != OFF_GRID]
        if c.load_kg > EPS:
            acts.append(Action("silo"))
        acts.append(Action("wait"))
        return acts

    def apply(self, c: GrainCartTractor, a: Action, actor: str, rationale: str = "") -> None:
        self.m["decisions"] += 1
        msg = command_message(self.seq, self.t, c.id, a.kind, a.target, actor)
        self.seq += 1
        drop = float(self.cfg["comm"]["drop_prob"])
        if drop > 0 and self.rng.random() < drop:
            msg["checksum"] ^= 0xFFFF                 # corrupted or lost in transit
        if not verify(msg):
            self.m["lost_commands"] += 1
            c.state, c.timer, c.task = State.SAFE_HOLD, int(self.cfg["comm"]["hold_ticks"]), "idle"
            self._account(actor, c.id, "fallback", "SAFE_HOLD", "command failed checksum or was lost")
            return
        valid = a in self.candidates(c)
        if not valid:
            self._account(actor, c.id, "dispatch", "wait", f"rejected invalid action {a.kind}:{a.target}")
            a = Action("wait")
        if self.record or actor not in ("engine",):
            if self.record:
                self._account(actor, c.id, "dispatch", f"{a.kind}:{a.target or ''}", rationale)
        c.intent = a.kind
        if a.kind == "serve":
            h = self.by_id[a.target]
            c.task, c.serve, h.server = "serve", h.id, c.id
            c.state, c.target, c.replan_at = State.EN_ROUTE, h.pos, self.t
            self.plans.pop(c.id, None)
        elif a.kind == "silo":
            c.task, c.serve, c.state, c.target = "silo", None, State.TO_GATE, self.field.gate
            c.replan_at = self.t
            self.plans.pop(c.id, None)
        else:
            c.task, c.state, c.target = "wait", State.IDLE, -1
            c.decide_at = self.t + self.p.wait_ticks

    def wake_waiting(self) -> None:
        for c in self.carts:
            if c.task == "wait":
                c.decide_at = min(c.decide_at, self.t)

    def _account(self, actor, subject, kind, decision, rationale="", constraint=None, alternatives=None):
        self.accountability.append(AccountabilityRecord(self.t, actor, subject, kind, decision, rationale,
                                                        alternatives or [], constraint))

    # main loop

    def run(self, policy, max_ticks: int | None = None) -> dict:
        self.policy_name = getattr(policy, "name", type(policy).__name__)
        cap = self.p.max_ticks if max_ticks is None else max_ticks
        while not self.done and self.t < cap:
            c = self.next_decision()
            if c is not None:
                a = policy.decide(self, c)
                self.apply(c, a, self.policy_name)
                continue
            self.step()
        from ..telemetry.metrics import summarize
        return summarize(self)

    def advance(self, policy, ticks: int) -> None:
        """run decisions and steps until `ticks` more ticks have passed or the run ends."""
        end = min(self.t + ticks, self.p.max_ticks)
        while not self.done and self.t < end:
            c = self.next_decision()
            if c is not None:
                self.apply(c, policy.decide(self, c), getattr(policy, "name", "policy"))
                continue
            self.step()

    def step(self) -> None:
        f, p = self.field, self.p
        before = {a.id: a.pos for a in self.agents}
        moved: set[str] = set()
        self._timed_states()
        self._labour_checks()

        # phase a: harvesters
        props = {}
        intent = {}
        for h in self.harvesters:
            want = self._harvester_wants(h)
            intent[h.id] = want
            if want != h.pos and want >= 0:
                props[h.id] = (h.pos, want, h.fuel_l)
        fixed = {a.pos: a.id for a in self.agents if a.on_grid and a.id not in props}
        final, blocked = resolve(f, props, [h.id for h in self.harvesters], fixed)
        self._log_blocks(blocked)
        for k, h in enumerate(self.harvesters):
            if h.id in final and final[h.id] != h.pos:
                self._move(h, final[h.id])
                moved.add(h.id)
                h.blocked = 0
            elif h.id in props:
                h.state = State.BLOCKED
                h.blocked += 1
                if h.blocked >= DEADLOCK_TICKS + 4 * k:
                    self._sidestep_harvester(h)

        # phase b: carts
        props = {}
        for c in self.carts:
            if not c.on_grid or c.state in TIMED or c.state == State.DONE or c.cooldown > 0:
                continue
            want = self._cart_wants(c)
            if want != c.pos:
                props[c.id] = (c.pos, want, c.fuel_l)
        fixed = {a.pos: a.id for a in self.agents if a.on_grid and a.id not in props}
        prio = sorted(props, key=lambda i: (self.by_id[i].task != "serve", self.by_id[i].task != "silo", i))
        final, blocked = resolve(f, props, prio, fixed)
        self._log_blocks(blocked)
        for k, c in enumerate(self.carts):
            if c.id in final and final[c.id] != c.pos:
                self._move(c, final[c.id])
                moved.add(c.id)
                c.blocked = 0
            elif c.id in props:
                c.replan_at = self.t + 1          # blocked: replan next tick
                c.blocked += 1
                if c.blocked >= DEADLOCK_TICKS + 3 * k:
                    self._sidestep_cart(c)

        after = {a.id: a.pos for a in self.agents}
        errs = joint_move_valid(f, before, after)
        if errs:
            self.m["collisions"] += len(errs)
            for e in errs:
                self._account("audit", "fleet", "collision", e.id, constraint=e.id)

        self._transfers()
        self._gate_events()
        self._accumulate(moved)
        if self.record:
            for a in self.agents:
                self.records.append(telemetry_record(self.seq, self.t, self.t * p.dt_s, a))
                self.seq += 1
            from ..telemetry.frames import frame
            self.frames.append(frame(self, self.cell_events, self.t % self.metrics_every == 0))
            self.cell_events = []
        self.t += 1
        self._check_done()

    # deadlock breaking: the shield guarantees safety, not progress. an agent whose
    # moves keep being rejected steps aside to a free neighbour and then resumes.

    def _free_side(self, a, avoid: set[int]) -> int | None:
        f = self.field
        best = None
        for v in f.nbrs[a.pos]:
            if f.kind[v] == CellKind.OBSTACLE or v in self.occ or v == f.gate or v in avoid:
                continue
            score = (f.kind[v] == CellKind.CROP,)
            if best is None or score < best[0]:
                best = (score, v)
        return None if best is None else best[1]

    def _sidestep_harvester(self, h: CombineHarvester) -> None:
        ahead = set()
        for o in self.harvesters:
            if o is not h and o.on_grid:
                ahead.update(o.route[o.route_i:o.route_i + 4])
        v = self._free_side(h, ahead)
        if v is None:
            return
        h.route = h.route[:h.route_i] + [v, h.pos] + h.route[h.route_i:]
        h.blocked = 0
        self._account("engine", h.id, "deadlock", "SIDESTEP", f"blocked {DEADLOCK_TICKS}+ ticks, steps aside to cell {v}")

    def _sidestep_cart(self, c: GrainCartTractor) -> None:
        v = self._free_side(c, self._route_ahead(None))
        if v is None:
            return
        self.plans[c.id] = (self.t, [c.pos, v, v])
        c.replan_at = self.t + 3
        c.blocked = 0
        self._account("engine", c.id, "deadlock", "SIDESTEP", f"blocked {DEADLOCK_TICKS}+ ticks, steps aside to cell {v}")

    # harvester behaviour

    def _harvester_wants(self, h: CombineHarvester) -> int:
        f = self.field
        if h.state in TIMED or h.state == State.DONE or not h.on_grid:
            return h.pos
        if h.breakdown_at >= 0 and self.t >= h.breakdown_at:
            h.breakdown_at = -1
            h.state, h.timer = State.BROKEN, h.breakdown_ticks
            self._account("environment", h.id, "disruption", "BROKEN",
                          f"breakdown for {self.p.hours(h.breakdown_ticks):.2f} h")
            return h.pos
        if self.weather_tick is not None and self.t >= self.weather_tick:
            h.route_i = len(h.route)              # rain: stop cutting, standing crop is lost
        if h.cooldown > 0:
            return h.pos
        if h.route_i >= len(h.route):
            if h.load_kg > EPS:
                if h.state != State.FINISHED:
                    self.wake_waiting()
                h.state = State.FINISHED
                return h.pos
            self._exit(h)
            return h.pos
        nxt = h.route[h.route_i]
        if f.kind[nxt] == CellKind.CROP and h.load_kg + f.yield_kg[nxt] > h.capacity_kg + EPS:
            if h.state != State.FULL:
                self.wake_waiting()
            h.state = State.FULL
            return h.pos
        server = self.by_id.get(h.server) if h.server else None
        if server is not None and server.on_grid and f.adjacent(server.pos, h.pos) and h.load_kg > EPS:
            if self._follow_cell(server, h, nxt) is None:
                h.state = State.UNLOADING          # cart cannot keep up, unload standing
                return h.pos
        return nxt

    def _harvest_cell(self, h: CombineHarvester, cell: int) -> None:
        f = self.field
        y = float(f.yield_kg[cell])
        h.load_kg = min(h.capacity_kg, h.load_kg + y)
        h.harvested_kg += y
        f.kind[cell] = CellKind.HARVESTED
        f.yield_kg[cell] = 0.0

    def _exit(self, h: CombineHarvester) -> None:
        self.occ.pop(h.pos, None)
        h.pos, h.state, h.intent = OFF_GRID, State.DONE, "exit"
        if h.server:
            c = self.by_id[h.server]
            self._end_service(c)
        self._account("engine", h.id, "lifecycle", "EXIT", "route complete and tank empty")

    # cart behaviour

    def _cart_wants(self, c: GrainCartTractor) -> int:
        f = self.field
        if c.task == "serve":
            h = self.by_id[c.serve]
            if not h.on_grid:
                self._end_service(c)
                return c.pos
            nxt = self._follow_cell(c, h, h.pos)
            if nxt is not None:                   # one step keeps or restores adjacency
                c.state = State.SERVING
                return nxt
            c.state = State.EN_ROUTE
            return self._path_step(c, lambda: self._approach_goal(c, h))
        if c.task == "silo":
            c.state = State.TO_GATE
            return self._path_step(c, lambda: f.gate)
        # idle or waiting: keep clear of harvester routes and the gate
        if c.pos == f.gate or c.pos in self._route_ahead(None):
            return self._evade(c)
        return c.pos

    def _route_ahead(self, exclude: str | None) -> set[int]:
        cells = set()
        for h in self.harvesters:
            if h.on_grid and h.id != exclude:
                cells.update(h.route[h.route_i:h.route_i + self.lookahead])
                cells.add(h.pos)
        return cells

    def _evade(self, c: GrainCartTractor) -> int:
        f = self.field
        ahead = self._route_ahead(None)
        best = None
        for v in f.nbrs[c.pos]:
            if f.kind[v] == CellKind.OBSTACLE or v in self.occ or v == f.gate:
                continue
            score = (v in ahead, f.kind[v] == CellKind.CROP)
            if best is None or score < best[0]:
                best = (score, v)
        return c.pos if best is None else best[1]

    def _approach_goal(self, c: GrainCartTractor, h: CombineHarvester) -> int:
        f = self.field
        ahead = set(h.route[h.route_i:h.route_i + self.lookahead])
        best = None
        for v in f.nbrs[h.pos]:
            if f.kind[v] == CellKind.OBSTACLE or v == f.gate:
                continue
            other = self.occ.get(v)
            if other is not None and other != c.id:
                continue
            score = (v in ahead, f.kind[v] == CellKind.CROP, f.manhattan(c.pos, v))
            if best is None or score < best[0]:
                best = (score, v)
        return h.pos if best is None else best[1]

    def _follow_cell(self, c: GrainCartTractor, h: CombineHarvester, hnext: int) -> int | None:
        """the cell the cart takes to stay beside the harvester at hnext, or None."""
        f = self.field
        ahead = set(h.route[h.route_i:h.route_i + self.lookahead])
        best = None
        for v in (c.pos, *f.nbrs[c.pos]):
            if v == hnext or f.kind[v] == CellKind.OBSTACLE or not f.adjacent(v, hnext):
                continue
            other = self.occ.get(v)
            if other is not None and other not in (c.id, h.id):
                continue
            if v == h.pos and hnext == h.pos:
                continue
            score = (v in ahead, f.kind[v] == CellKind.CROP, v != c.pos)
            if best is None or score < best[0]:
                best = (score, v)
        return None if best is None else best[1]

    def _path_step(self, c: GrainCartTractor, goal_fn) -> int:
        plan = self.plans.get(c.id)
        k = self.t - plan[0] if plan else -1
        if (plan is None or self.t >= c.replan_at or k < 0 or k >= len(plan[1])
                or plan[1][k] != c.pos):
            plan = self._plan(c, goal_fn())
            k = 0
        cells = plan[1]
        return cells[k + 1] if k + 1 < len(cells) else c.pos

    def _plan(self, c: GrainCartTractor, goal: int) -> tuple[int, list[int]]:
        f, p = self.field, self.p
        c.target = goal
        w = p.window
        vres, eres = set(), set()
        for h in self.harvesters:
            if not h.on_grid:
                continue
            pred = self._predict(h, w)
            for k, cell in enumerate(pred):
                vres.add((self.t + k, cell))
                if k and pred[k - 1] != cell:
                    eres.add((self.t + k - 1, pred[k - 1], cell))
        for o in self.carts:
            if o.id == c.id or not o.on_grid:
                continue
            plan = self.plans.get(o.id)
            if plan and o.task in ("serve", "silo") and o.state != State.SERVING:
                t0, cells = plan
                for tt in range(self.t, self.t + w + 1):
                    k = tt - t0
                    cell = cells[min(max(k, 0), len(cells) - 1)]
                    vres.add((tt, cell))
                    if 0 <= k < len(cells) - 1 and cells[k] != cells[k + 1]:
                        eres.add((tt, cells[k], cells[k + 1]))
            else:
                for tt in range(self.t, self.t + w + 1):
                    vres.add((tt, o.pos))
        vres.discard((self.t, c.pos))
        path = st_astar(f, c.pos, goal, self.t, vres, eres, window=w, crop_cost=p.crop_cell_cost,
                        weight=self.astar_weight)
        if path is None:
            path = astar(f, c.pos, goal, crop_cost=p.crop_cell_cost) or [c.pos]
        plan = (self.t, path)
        self.plans[c.id] = plan
        c.replan_at = self.t + p.replan_ticks
        return plan

    def _predict(self, h: CombineHarvester, w: int) -> list[int]:
        """harvester cells for the next w ticks assuming it keeps moving."""
        out, pos, i, cd = [h.pos], h.pos, h.route_i, h.cooldown
        moving = h.state not in (*TIMED, State.FULL, State.FINISHED, State.UNLOADING, State.DONE)
        f, kw, km = self.field, self.p.harvester.ticks_per_cell_work, self.p.harvester.ticks_per_cell_move
        for _ in range(w):
            if moving and cd == 0 and i < len(h.route):
                pos = h.route[i]
                cd = (kw if f.kind[pos] == CellKind.CROP else km) - 1
                i += 1
            elif cd > 0:
                cd -= 1
            out.append(pos)
        return out

    def _end_service(self, c: GrainCartTractor) -> None:
        if c.serve:
            h = self.by_id[c.serve]
            if h.server == c.id:
                h.server = None
        c.serve, c.task, c.state, c.decide_at = None, "idle", State.IDLE, self.t
        self.plans.pop(c.id, None)
        self.wake_waiting()

    # effects

    def _move(self, a, dst: int) -> None:
        f, p = self.field, self.p
        src = a.pos
        r0, c0 = f.rc(src)
        r1, c1 = f.rc(dst)
        a.heading = {(0, 1): 0, (1, 0): 1, (0, -1): 2, (-1, 0): 3}[(r1 - r0, c1 - c0)]
        self.occ.pop(src, None)
        self.occ[dst] = a.id
        a.pos = dst
        a.dist_cells += 1
        if f.kind[dst] != CellKind.GATE:
            f.passes[dst] += 1
        if isinstance(a, CombineHarvester):
            a.route_i += 1
            if f.kind[dst] == CellKind.CROP:
                self._harvest_cell(a, dst)
                a.state = State.HARVESTING
                a.cooldown = p.harvester.ticks_per_cell_work - 1
                if a.load_kg >= self.request_frac * a.capacity_kg:
                    self.wake_waiting()
            else:
                a.state = State.TRANSIT
                a.cooldown = p.harvester.ticks_per_cell_move - 1
        else:
            if f.kind[dst] == CellKind.CROP and not f.trampled[dst]:
                lost = float(f.yield_kg[dst]) * p.trample_loss_frac
                f.yield_kg[dst] -= lost
                f.trampled[dst] = True
                self.m["trampled_kg"] += lost
            a.cooldown = p.cart.ticks_per_cell_move - 1
        if self.record or self.stream:
            self.cell_events.append({"i": dst, "k": int(f.kind[dst]), "p": int(f.passes[dst]),
                                     "t": bool(f.trampled[dst])})

    def _transfers(self) -> None:
        f = self.field
        for c in self.carts:
            if c.task != "serve" or not c.on_grid:
                continue
            h = self.by_id[c.serve]
            if not h.on_grid or not f.adjacent(c.pos, h.pos):
                continue
            c.state = State.SERVING
            d = transfer_amount(h.load_kg, c.load_kg, c.capacity_kg, self.p.harvester.unload_kg_tick)
            h.load_kg -= d
            c.load_kg += d
            assert c.load_kg <= c.capacity_kg + EPS and h.load_kg >= -EPS
            if c.load_kg >= c.capacity_kg - 1.0 or h.load_kg <= 1.0:
                h.load_kg = max(0.0, h.load_kg)
                if h.state in (State.FULL, State.UNLOADING):
                    h.state = State.TRANSIT
                self._end_service(c)

    def _gate_events(self) -> None:
        f = self.field
        for c in self.carts:
            if c.on_grid and c.task == "silo" and c.pos == f.gate:
                self.occ.pop(c.pos, None)
                c.pos, c.state, c.off_phase = OFF_GRID, State.ROAD, "out"
                c.timer = self._road_ticks()
                c.road_m += f.road_m
                self.plans.pop(c.id, None)
            elif not c.on_grid and c.off_phase == "enter" and f.gate not in self.occ:
                c.pos = f.gate
                self.occ[f.gate] = c.id
                c.state, c.task, c.off_phase, c.decide_at = State.IDLE, "idle", "", self.t

    def _timed_states(self) -> None:
        p = self.p
        for a in self.agents:
            if a.state in TIMED:
                a.timer -= 1
                if a.timer <= 0:
                    if a.state == State.REFUELING:
                        a.fuel_l = a.fuel_tank_l
                    if isinstance(a, CombineHarvester):
                        a.state = State.TRANSIT
                    else:
                        a.state = {"serve": State.EN_ROUTE, "silo": State.TO_GATE}.get(a.task, State.IDLE)
                        if a.task == "wait":
                            a.decide_at = self.t
                continue
            if a.cooldown > 0 and a.on_grid:
                a.cooldown -= 1
            if a.on_grid and a.state != State.DONE and a.fuel_l <= p.fuel_reserve_frac * a.fuel_tank_l:
                a.state, a.timer = State.REFUELING, p.refuel_ticks
                self.m["refuels"] += 1
                self._account("engine", a.id, "service", "REFUELING", "fuel below reserve")
        for c in self.carts:
            if c.on_grid or c.state == State.DONE:
                continue
            if c.off_phase in ("out", "unload", "back"):
                c.timer -= 1
            if c.off_phase == "out" and c.timer <= 0:
                c.off_phase, c.state = "queue", State.SILO
                self.silo_queue.append(c.id)
            elif c.off_phase == "unload" and c.timer <= 0:
                self.m["delivered_kg"] += c.load_kg
                c.delivered_kg += c.load_kg
                c.load_kg, c.trips = 0.0, c.trips + 1
                c.fuel_l = c.fuel_tank_l           # fuel bowser at the silo yard
                self.silo_busy = None
                c.off_phase, c.state, c.timer = "back", State.ROAD, self._road_ticks()
                c.road_m += self.field.road_m
            elif c.off_phase == "back" and c.timer <= 0:
                c.off_phase = "enter"
        if self.silo_busy is None and self.silo_queue:
            cid = self.silo_queue.pop(0)
            c = self.by_id[cid]
            c.off_phase, self.silo_busy = "unload", cid
            c.timer = max(1, math.ceil(c.load_kg / p.silo_unload_kg_tick))

    def _labour_checks(self) -> None:
        for a in self.agents:
            if a.state == State.DONE:
                continue
            op = a.operators[-1]
            if op.worked_ticks >= self._cap_ticks(op):
                self.m["operator_shifts"].append(self._shift_record(a, op))
                a.operators.append(Operator(self.t + self.p.crew_change_ticks))
                self.m["crew_changes"] += 1
                if a.on_grid:
                    if a.state not in TIMED:
                        a.state, a.timer = State.CREW_CHANGE, self.p.crew_change_ticks
                else:
                    a.timer += self.p.crew_change_ticks
                self._account("engine", a.id, "crew_change", "CREW_CHANGE",
                              "legal shift plus overtime reached", constraint=R_LABOR.id)

    def _shift_record(self, a, op: Operator) -> dict:
        return {"agent": a.id, "start_h": self.hour_of_day(op.start_tick),
                "worked_h": self.p.hours(op.worked_ticks), "night_h": self.p.hours(op.night_ticks)}

    def _accumulate(self, moved: set[str]) -> None:
        p = self.p
        night = self.is_night()
        for a in self.agents:
            if a.state == State.DONE:
                continue
            op = a.operators[-1]
            if self.t >= op.start_tick:
                op.worked_ticks += 1
                op.night_ticks += night
            mp = p.harvester if isinstance(a, CombineHarvester) else p.cart
            if a.state in (State.REFUELING, State.CREW_CHANGE, State.BROKEN):
                rate = 0.0
                if isinstance(a, CombineHarvester):
                    self.m["downtime_ticks"] += 1
            elif isinstance(a, CombineHarvester):
                rate = mp.fuel_l_tick["work" if a.state == State.HARVESTING else
                                      "move" if a.state == State.TRANSIT else "idle"]
                if a.state in H_IDLE:
                    a.idle_ticks += 1
            elif not a.on_grid:
                rate = mp.fuel_l_tick["road" if a.state == State.ROAD else "idle"]
            else:
                rate = mp.fuel_l_tick["move" if (a.id in moved or a.cooldown > 0) else "idle"]
                if a.task in ("idle", "wait") and a.id not in moved:
                    a.idle_ticks += 1
                    self.m["cart_idle_ticks"] += 1
            used = min(a.fuel_l, rate)
            a.fuel_l -= used
            a.fuel_used_l += used

    def _log_blocks(self, blocked) -> None:
        for aid, rule in blocked:
            self.m["shield_blocks"] += 1
            self.m["shield_by_rule"][rule.id] = self.m["shield_by_rule"].get(rule.id, 0) + 1
            if self.record:
                self._account("shield", aid, "safety_block", "WAIT", rule.description, constraint=rule.id)

    def _check_done(self) -> None:
        if any(h.state != State.DONE for h in self.harvesters):
            return
        if any(c.load_kg > EPS for c in self.carts) or self.silo_busy or self.silo_queue:
            return
        self.done = True
        self.m["completion_tick"] = self.t
