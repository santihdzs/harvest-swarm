"""selection hyper-heuristic (burke et al. 2013): at each decision epoch a
shallow decision tree picks which low-level rule decides. the tree is trained
offline on states labelled by the rollout expert: the target is the rule whose
choice agrees with the expert, preferring the cheaper rule on ties. depth is
capped so the selector stays readable as a handful of if-then rules.
"""
from __future__ import annotations

import json
import pickle

import numpy as np
from sklearn.tree import DecisionTreeClassifier, export_text

from ..config import ROOT
from ..decision.dispatch import RULES, features, liveness_guard

LOW_LEVEL = ["nearest", "fullest", "earliest_fill", "auction"]
STATE_FEATURES = ["max_fill", "min_slack", "cart_fill", "free_carts", "silo_cycle", "night", "n_cand", "min_eta"]
MODEL = ROOT / "models" / "selection_hh.pkl"


def state_summary(x: np.ndarray) -> np.ndarray:
    serve = x[:, 0] == 1
    s = x[serve] if serve.any() else np.zeros((1, x.shape[1]))
    return np.array([s[:, 3].max(), s[:, 6].min(), x[0, 7], x[0, 12], x[0, 11], x[0, 16],
                     float(serve.sum()), s[:, 5].min()])


def rule_choices(cfg, x: np.ndarray) -> list[int]:
    return [int(np.argmax(RULES[r](cfg).scores(x))) for r in LOW_LEVEL]


def train(cfg: dict, data_file: str, depth: int = 4, seed: int = 0) -> dict:
    data = pickle.loads((ROOT / "results" / "training" / data_file).read_bytes())
    rules = [RULES[r](cfg) for r in LOW_LEVEL]
    X, y = [], []
    for d in data:
        x = d["cand"]
        picks = [int(np.argmax(r.scores(x))) for r in rules]
        agree = [i for i, p in enumerate(picks) if p == d["label"]]
        if agree:
            X.append(state_summary(x))
            y.append(agree[0])
    X, y = np.array(X), np.array(y)
    clf = DecisionTreeClassifier(max_depth=depth, min_samples_leaf=20, random_state=seed).fit(X, y)
    meta = {"depth": depth, "samples": int(len(y)), "coverage": float(len(y) / max(1, len(data))),
            "train_acc": float(clf.score(X, y)),
            "label_share": {LOW_LEVEL[k]: float(np.mean(y == k)) for k in range(len(LOW_LEVEL))},
            "rules": export_text(clf, feature_names=STATE_FEATURES, class_names=LOW_LEVEL)}
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_bytes(pickle.dumps(clf))
    (ROOT / "results" / "training" / "selection_hh.json").write_text(json.dumps(meta, indent=2))
    return meta


class SelectionPolicy:
    name = "selection_hh"

    def __init__(self, cfg: dict, clf):
        self.rules = [RULES[r](cfg) for r in LOW_LEVEL]
        self.clf = clf
        self.usage = np.zeros(len(LOW_LEVEL), int)

    def decide(self, sim, c):
        acts, x = features(sim, c)
        k = int(self.clf.predict(state_summary(x)[None])[0])
        self.usage[k] += 1
        s = self.rules[k].scores(x)
        i, _ = liveness_guard(acts, x, int(np.argmax(s)), s)
        return acts[i]


def load_selection(cfg: dict, **_):
    return SelectionPolicy(cfg, pickle.loads(MODEL.read_bytes()))
