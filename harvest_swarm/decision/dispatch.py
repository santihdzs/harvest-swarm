"""cart dispatch: which harvester a free cart serves, or whether it dumps at the
silo or waits. all policies score the same candidate set built from the same
features, so rules, the auction, gp-evolved rules and neural policies are
interchangeable and comparable.

complexity per decision: o(H * C) feature construction for H harvesters and
C carts, plus o(R) for each time-to-full estimate along a route of length R.
"""
from __future__ import annotations

import math

import numpy as np

from ..sim.agents import OFF_GRID, State
from ..sim.engine import Action

FEATURES = ["is_serve", "is_silo", "is_wait", "h_fill", "ttf", "eta", "slack", "cart_fill",
            "room_ratio", "h_remaining", "gate_dist", "silo_cycle", "free_carts", "h_stopped",
            "rival_eta", "arrival_load", "night", "base_pick"]
NF = len(FEATURES)
T_NORM = 600.0          # 600 ticks = 30 min at dt = 3 s


def cart_availability(sim, o) -> tuple[float, int]:
    """when cart o is next free and where it will be (ticks, cell)."""
    f = sim.field
    if not o.on_grid:
        road = sim._road_ticks()
        rest = {"out": o.timer + road + o.load_kg / sim.p.silo_unload_kg_tick + road,
                "queue": road + o.load_kg / sim.p.silo_unload_kg_tick + road,
                "unload": o.timer + road, "back": o.timer, "enter": 0}.get(o.off_phase, 0)
        return float(rest), f.gate
    if o.task in ("idle", "wait"):
        return 0.0, o.pos
    if o.task == "silo":
        d = f.manhattan(o.pos, f.gate)
        return d + sim.silo_cycle_ticks(o.load_kg), f.gate
    if o.task == "serve":
        h = sim.by_id[o.serve]
        travel = f.manhattan(o.pos, h.pos) if h.on_grid else 0
        service = h.load_kg / max(sim.p.harvester.unload_kg_tick, 1e-9)
        return travel + service, h.pos if h.on_grid else o.pos
    return 0.0, o.pos


def features(sim, c) -> tuple[list, np.ndarray]:
    """candidate actions for cart c and their feature matrix (n_actions x NF)."""
    acts = sim.candidates(c)
    f = sim.field
    nf = f.rows + f.cols
    cycle = sim.silo_cycle_ticks(c.load_kg + 0.5 * c.capacity_kg) / T_NORM
    others = [o for o in sim.carts if o.id != c.id and o.state != State.DONE]
    avail = [cart_availability(sim, o) for o in others]
    free = sum(1 for a, _ in avail if a == 0) / max(1, len(sim.carts))
    room = c.capacity_kg - c.load_kg
    night = float(sim.is_night())
    rows = []
    for a in acts:
        x = np.zeros(NF)
        x[7], x[10], x[11], x[12], x[16] = c.load_kg / c.capacity_kg, f.manhattan(c.pos, f.gate) / nf, cycle, free, night
        if a.kind == "serve":
            h = sim.by_id[a.target]
            ttf = sim.time_to_full(h)
            eta = sim.cart_eta(c, h.pos)
            rate = sim.harvest_rate_kg_tick(h)
            rival = min((t + sim.travel_ticks(p, h.pos) for t, p in avail), default=math.inf)
            x[0] = 1
            x[3] = h.load_kg / h.capacity_kg
            x[4] = min(ttf, 4 * T_NORM) / T_NORM
            x[5] = eta / T_NORM
            x[6] = max(-4.0, min(4.0, (ttf - eta) / T_NORM))
            x[8] = room / h.capacity_kg
            x[9] = sim.remaining_grain(h) / h.capacity_kg
            x[13] = float(h.state in (State.FULL, State.FINISHED, State.UNLOADING))
            x[14] = min(rival, 4 * T_NORM) / T_NORM
            x[15] = min(h.capacity_kg, h.load_kg + rate * eta) / max(room, 1.0)
        elif a.kind == "silo":
            x[1] = 1
        else:
            x[2] = 1
        rows.append(x)
    x = np.array(rows)
    # residual hint: which candidate the best hand rule (nearest) would take
    x[int(np.argmax(_base_rule(sim.cfg).scores(x))), 17] = 1.0
    return acts, x


_BASE: dict = {}


def _base_rule(cfg):
    key = id(cfg)
    if key not in _BASE:
        _BASE.clear()
        _BASE[key] = NearestPolicy(cfg)
    return _BASE[key]


def liveness_guard(acts, x: np.ndarray, choice: int, scores: np.ndarray | None = None) -> tuple[int, bool]:
    """a learned or evolved policy may not leave a stopped combine unserved while
    this cart waits. if it tries, take its own best-scored serve on a stopped,
    unassigned combine instead. the rule baselines never trigger this."""
    if acts[choice].kind != "wait":
        return choice, False
    stopped = np.flatnonzero((x[:, 0] == 1) & (x[:, 13] == 1))
    if len(stopped) == 0:
        return choice, False
    if scores is None:
        return int(stopped[np.argmin(x[stopped, 5])]), True
    return int(stopped[np.argmax(scores[stopped])]), True


class ScorePolicy:
    """argmax over candidate scores; subclasses define score(x) per row."""
    name = "score"

    def __init__(self, cfg: dict):
        pol = cfg["policy"]
        self.request = float(pol["request_frac"])
        self.silo = float(pol["silo_frac"])
        self.lead = float(pol.get("lead_min", 4.0)) * 60.0 / float(cfg["sim"]["dt_s"]) / T_NORM

    def scores(self, x: np.ndarray) -> np.ndarray:
        raise NotImplementedError

    def decide(self, sim, c) -> Action:
        acts, x = features(sim, c)
        s = self.scores(x)
        return acts[int(np.argmax(s))]


class NearestPolicy(ScorePolicy):
    """proposal baseline: when a harvester asks (fill above threshold), the nearest
    free cart goes. carts dump once they pass the silo threshold."""
    name = "nearest"

    def scores(self, x):
        s = np.full(len(x), -1e9)
        full = x[:, 7] >= self.silo
        for i, r in enumerate(x):
            if r[1] and full[i]:
                s[i] = 1e6
            elif r[0] and not full[i] and (r[3] >= self.request or r[13]):
                s[i] = -r[5]
            elif r[2]:
                s[i] = -1e3
        return s


class FullestPolicy(NearestPolicy):
    """serve the fullest requesting harvester."""
    name = "fullest"

    def scores(self, x):
        s = super().scores(x)
        serve = (x[:, 0] == 1) & (s > -1e3)
        s[serve] = x[serve, 3]
        return s


class EarliestFillPolicy(NearestPolicy):
    """predictive: dispatch so the cart arrives before the tank fills; serve the
    harvester that fills first."""
    name = "earliest_fill"

    def scores(self, x):
        s = np.full(len(x), -1e9)
        for i, r in enumerate(x):
            if r[1] and r[7] >= self.silo:
                s[i] = 1e6
            elif r[0] and r[7] < self.silo and (r[6] <= self.lead or r[13]):
                s[i] = -r[4]
            elif r[2]:
                s[i] = -1e3
        return s


class AuctionPolicy(ScorePolicy):
    """the proposal's market-based allocation (dias et al. 2006; lagoudakis et al.
    2005): every harvester that requests unloading (fill above the request
    threshold, or stopped) is auctioned, every cart bids its predicted arrival
    (time until it is free plus planned-route travel) and the earliest arrival
    wins. busy carts bid too, so a nearby cart that is about to be free can beat
    a distant idle one. a free cart serves the most urgent request it wins,
    dumps once past the silo threshold, and otherwise waits.
    """
    name = "auction"

    def scores(self, x):
        s = np.full(len(x), -1e9)
        silo_i = np.flatnonzero(x[:, 1] == 1)
        wait_i = np.flatnonzero(x[:, 2] == 1)
        if len(silo_i) and x[0, 7] >= self.silo:
            s[silo_i[0]] = 1.0
            return s
        req = (x[:, 0] == 1) & ((x[:, 3] >= self.request) | (x[:, 13] == 1))
        won = req & (x[:, 5] <= x[:, 14] + 1e-9)
        if won.any():
            i = np.flatnonzero(won)
            s[i[np.argmin(x[i, 4])]] = 1.0
        else:
            s[wait_i[0]] = 1.0
        return s


class RandomPolicy(ScorePolicy):
    """sanity floor for the bake-off."""
    name = "random"

    def __init__(self, cfg, seed=0):
        super().__init__(cfg)
        self.rng = np.random.default_rng(seed)

    def scores(self, x):
        return self.rng.random(len(x))


RULES = {p.name: p for p in (NearestPolicy, FullestPolicy, EarliestFillPolicy, AuctionPolicy)}


def make_policy(name: str, cfg: dict, **kw):
    if name in RULES:
        return RULES[name](cfg)
    if name == "random":
        return RandomPolicy(cfg, **kw)
    if name == "rollout":
        from .rollout import RolloutPolicy
        return RolloutPolicy(cfg, **kw)
    if name in ("learned", "bc", "dagger", "ppo", "mappo"):
        from ..learn.policy import load_learned
        return load_learned(cfg, **kw)
    if name in ("gphh", "selection_hh"):
        from ..hh import load_hh
        return load_hh(name, cfg, **kw)
    raise KeyError(f"unknown policy {name}")
