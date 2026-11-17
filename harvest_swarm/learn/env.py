"""dispatch as an asynchronous multi-agent semi-mdp.

decisions from all carts form one sequence. each cart is an agent sharing
one policy (parameter sharing); the reward between consecutive decisions is
the negative change of each J term, so the undiscounted return telescopes to
-(J_final - J_0) and the optimal policy minimises J. terms stay separate for
the reward ablation.
"""
from __future__ import annotations

import numpy as np

from ..config import load_config
from ..decision.dispatch import features
from ..sim.agents import State
from ..sim.engine import Simulation
from ..telemetry.metrics import TERMS, j_terms

REWARD_SCALE = 1000.0          # rewards in thousands of mxn
HF, CF, GF = 8, 9, 5           # harvester token, cart token, global feature sizes


def state_tokens(sim) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """centralised critic input: one token per harvester and per cart plus globals."""
    f = sim.field
    hs = []
    for h in sim.harvesters:
        ttf = sim.time_to_full(h) if h.on_grid else 0.0
        r, c = f.rc(h.pos) if h.on_grid else (0, 0)
        hs.append([h.load_kg / h.capacity_kg, min(ttf, 2400) / 600, sim.remaining_grain(h) / h.capacity_kg / 10,
                   float(h.state in (State.FULL, State.FINISHED, State.UNLOADING)), float(h.server is not None),
                   r / f.rows, c / f.cols, float(h.on_grid)])
    cs = []
    from ..decision.dispatch import cart_availability
    for c in sim.carts:
        av, _ = cart_availability(sim, c)
        r, cc = f.rc(c.pos) if c.on_grid else f.rc(f.gate)
        cs.append([c.load_kg / c.capacity_kg, min(av, 2400) / 600, float(c.on_grid),
                   float(c.task == "serve"), float(c.task == "silo"), float(c.task in ("idle", "wait")),
                   r / f.rows, cc / f.cols, float(c.state != State.DONE)])
    crop = 1.0 - sim.m["delivered_kg"] / max(sim.initial_kg, 1.0)
    g = [sim.t / 2400.0, crop, float(sim.is_night()), sim.silo_cycle_ticks(15000) / 600, len(sim.carts) / len(sim.harvesters)]
    return np.array(hs, np.float32), np.array(cs, np.float32), np.array(g, np.float32)


def j_vector(sim) -> np.ndarray:
    t = j_terms(sim)
    return np.array([t[k] for k in TERMS], dtype=np.float64)


class DispatchEnv:
    """gym-like wrapper; step() advances the simulation to the next decision."""

    def __init__(self, cfg: dict, seed: int, record: bool = False):
        self.sim = Simulation(cfg, seed=seed, record=record)
        self.sim.policy_name = "env"
        self.cart = None
        self.prev_j = j_vector(self.sim)
        self.prev_t = 0
        self._advance()

    def _advance(self) -> None:
        sim = self.sim
        cap = sim.p.max_ticks
        while not sim.done and sim.t < cap:
            c = sim.next_decision()
            if c is not None:
                self.cart = c
                self.acts, self.x = features(sim, c)
                return
            sim.step()
        self.cart = None

    @property
    def done(self) -> bool:
        return self.cart is None

    def obs(self) -> dict:
        h, c, g = state_tokens(self.sim)
        return {"cand": self.x.astype(np.float32), "htok": h, "ctok": c, "g": g}

    def step(self, index: int, actor: str = "learned") -> tuple[np.ndarray, int]:
        """apply candidate `index`; return (reward vector per J term, elapsed ticks)."""
        self.sim.apply(self.cart, self.acts[index], actor)
        self._advance()
        j = j_vector(self.sim)
        r = -(j - self.prev_j) / REWARD_SCALE
        dt = self.sim.t - self.prev_t
        self.prev_j, self.prev_t = j, self.sim.t
        return r, dt


def train_family_cfgs() -> list[dict]:
    return [load_config(f"scenarios/{n}.yaml") for n in
            ("train_medium", "train_tight", "train_clustered", "train_lshape")]
