"""rollout lookahead (bertsekas 1997, 2013): the expensive expert.

for every candidate action of the deciding cart, clone the simulation, apply
the action, and simulate the base policy for `horizon` ticks. the action with
the lowest projected cost wins. with exact (full-length) rollouts the result
is never worse than the base policy (cost improvement property); with a
truncated horizon the tail is projected at the rollout's own pace:

    J_hat = J_so_far + (J_rollout / H) * remaining_grain / (delivery rate over H)

cost per decision: o(A * H * step) for A candidate actions.
"""
from __future__ import annotations

import numpy as np

from ..telemetry.metrics import j_terms


def projected_cost(sim, start_tick: int, start_cost: float, start_delivered: float) -> float:
    t = j_terms(sim)
    # unharvested and on-board grain are not lost mid-run, they are pending work
    raw_crop = t["crop"]
    so_far = t["J"] - raw_crop + sim.m["trampled_kg"] * float(sim.cfg["grain"]["price_mxn_t"]) / 1000.0
    if sim.done:
        return t["J"]
    span = max(1, sim.t - start_tick)
    rate_cost = (so_far - start_cost) / span
    on_board = sum(a.load_kg for a in sim.agents)
    delivered = sim.m["delivered_kg"] - start_delivered + 0.5 * on_board
    remaining = max(0.0, sim.initial_kg - sim.m["delivered_kg"] - 0.5 * on_board)
    rate = max(delivered / span, 1e-6)
    return so_far + rate_cost * remaining / rate


class RolloutPolicy:
    name = "rollout"

    def __init__(self, cfg: dict, base: str = "nearest", horizon: int | None = None):
        from .dispatch import make_policy
        self.cfg = cfg
        self.base_name = base
        self.base = make_policy(base, cfg)
        self.horizon = horizon
        self.last_scores: list[float] = []

    def _start(self, sim):
        t = j_terms(sim)
        so_far = t["J"] - t["crop"] + sim.m["trampled_kg"] * float(sim.cfg["grain"]["price_mxn_t"]) / 1000.0
        return so_far, sim.m["delivered_kg"]

    def evaluate(self, sim, c, actions) -> np.ndarray:
        scores = []
        for a in actions:
            s = sim.clone()
            cc = s.by_id[c.id]
            s.apply(cc, a, "rollout")
            c0, d0 = self._start(s)
            t0 = s.t
            s.run(self.base, max_ticks=None if self.horizon is None else s.t + self.horizon)
            scores.append(projected_cost(s, t0, c0, d0))
        return np.array(scores)

    def decide(self, sim, c):
        acts = sim.candidates(c)
        self.name = f"rollout_{self.base_name}"
        if len(acts) == 1:
            return acts[0]
        scores = self.evaluate(sim, c, acts)
        self.last_scores = list(scores)
        return acts[int(np.argmin(scores))]
