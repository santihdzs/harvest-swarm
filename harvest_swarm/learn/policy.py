"""inference wrapper for trained dispatch actors. the actor only picks among
the engine's candidate actions; motion and safety stay with the classical
planner and the shield, so a learned policy cannot break a physical rule."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch

from ..config import ROOT
from ..decision.dispatch import features, liveness_guard
from .nets import Actor

MODEL_DIR = ROOT / "models"


def resid_choice(scores: np.ndarray, x: np.ndarray, margin: float) -> int:
    """regret head: scores are predicted gains over the base rule's pick (thousand mxn).
    deviate from the rule only when the best predicted gain clears the margin."""
    base = int(np.argmax(x[:, 17]))
    best = int(np.argmax(scores))
    return best if scores[best] - scores[base] > margin else base


class LearnedPolicy:
    def __init__(self, actor: Actor, name: str = "learned", head: str = "policy", margin: float = 0.0,
                 sample: bool = False):
        self.actor = actor.eval()
        self.name = name
        self.head = head
        self.margin = margin
        # ppo policies are stochastic by construction and are evaluated by sampling;
        # a fixed generator per run keeps every result reproducible
        self.sample = sample
        self.rng = np.random.default_rng(0)

    @torch.no_grad()
    def scores(self, x: np.ndarray) -> np.ndarray:
        t = torch.as_tensor(x, dtype=torch.float32).unsqueeze(0)
        m = torch.ones(1, len(x), dtype=torch.bool)
        return self.actor(t, m)[0].numpy()

    def decide(self, sim, c):
        acts, x = features(sim, c)
        s = self.scores(x)
        if self.head == "regret":
            pick = resid_choice(s, x, self.margin)
        elif self.sample:
            p = np.exp(s - s.max())
            pick = int(self.rng.choice(len(s), p=p / p.sum()))
        else:
            pick = int(np.argmax(s))
        i, guarded = liveness_guard(acts, x, pick, s)
        # invalid-action mask: a cart with no room cannot receive grain, so it hauls
        if acts[i].kind == "serve" and c.capacity_kg - c.load_kg < 0.02 * c.capacity_kg:
            silo = [k for k, a in enumerate(acts) if a.kind == "silo"]
            if silo:
                i, guarded = silo[0], True
        if guarded:
            sim.m["liveness_overrides"] = sim.m.get("liveness_overrides", 0) + 1
        return acts[i]


def save_actor(actor: Actor, name: str, meta: dict) -> Path:
    MODEL_DIR.mkdir(exist_ok=True)
    path = MODEL_DIR / f"{name}.pt"
    torch.save({"state": actor.state_dict(), "meta": meta}, path)
    (MODEL_DIR / f"{name}.json").write_text(json.dumps(meta, indent=2, default=str))
    return path


def load_actor(name: str) -> tuple[Actor, dict]:
    blob = torch.load(MODEL_DIR / f"{name}.pt", weights_only=False)
    meta = blob["meta"]
    actor = Actor(**meta.get("arch", {}))
    actor.load_state_dict(blob["state"])
    return actor, meta


def load_learned(cfg: dict, model: str = "dagger_ppo", **_):
    torch.set_num_threads(1)
    actor, meta = load_actor(model)
    return LearnedPolicy(actor, name=model, head=meta.get("head", "policy"), margin=float(meta.get("margin", 0.0)),
                         sample=meta.get("method") == "ppo")
