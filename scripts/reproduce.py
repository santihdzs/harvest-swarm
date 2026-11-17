"""one command for every experiment, table and figure in the paper.

    uv run harvest-swarm reproduce            # uses trained models in models/
    RETRAIN=1 uv run harvest-swarm reproduce  # retrains every model first (about 2 h on 10 cores)
    QUICK=1 ...                               # 5 seeds instead of 20, for a smoke run

steps: tests -> (training) -> experiments e1..e7 -> tables + figures.
results are cached in results/runs/*.jsonl keyed by config hash, policy and
seed, so a rerun only computes what changed.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harvest_swarm.config import set_path  # noqa: E402
from harvest_swarm.experiments import TEST_SEEDS, family, run, write_json  # noqa: E402

QUICK = os.environ.get("QUICK") == "1"
SEEDS = TEST_SEEDS[:5] if QUICK else TEST_SEEDS
RES = ROOT / "results"

TRAIN = ["train_medium", "train_tight", "train_clustered", "train_lshape"]
HOLDOUT = ["holdout_large", "holdout_ditch", "holdout_far"]
RULES = ["nearest", "fullest", "earliest_fill", "auction"]
LEARNED = os.environ.get("LEARNED_MODEL", "dagger_ppo")


def sh(*cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT)


def train_all():
    py = [sys.executable, "-m"]
    sh(*py, "harvest_swarm.learn.train", "dagger", "--name", "dagger_attn", "--iters", "4", "--episodes", "27", "--epochs", "40")
    from harvest_swarm.config import load_config
    from harvest_swarm.hh.selection import train
    train(load_config(), "dagger_attn_data.pkl")
    sh(*py, "harvest_swarm.learn.train", "ppo", "--name", "ppo_attn", "--iters", "40", "--episodes", "18")
    sh(*py, "harvest_swarm.learn.train", "ppo", "--name", "dagger_ppo", "--init", "dagger_attn", "--iters", "20", "--episodes", "18", "--lr", "1e-4")
    sh(*py, "harvest_swarm.hh.gphh", "--pop", "24", "--gens", "8", "--episodes", "6")
    from harvest_swarm.telemetry.metrics import TERMS
    sh(*py, "harvest_swarm.learn.train", "ppo", "--name", "ablate_none", "--iters", "25", "--episodes", "18")
    for t in TERMS:
        sh(*py, "harvest_swarm.learn.train", "ppo", "--name", f"ablate_{t}", "--drop-term", t, "--iters", "25", "--episodes", "18")
    sh(*py, "harvest_swarm.learn.train", "dagger", "--name", "dagger_mlp", "--attention", "0", "--iters", "3", "--episodes", "27", "--epochs", "40")


def spec(policy, **kw):
    s = {"policy": policy, **kw}
    if policy in ("learned",):
        s.setdefault("model", LEARNED)
    return s


def e1_baseline_three_seeds():
    """week 3 checkpoint: classical baselines on fixed maps and three fixed seeds."""
    from harvest_swarm.config import load_config
    starter = load_config("starter.yaml")
    cases = [(f"starter|{p}", starter, spec(p)) for p in RULES]
    cases += [(f"train_medium|{p}", family("train_medium"), spec(p)) for p in RULES]
    return run("e1_baseline", cases, seeds=TEST_SEEDS[:3])


def e2_rules():
    pols = ["random", *RULES, "selection_hh"]
    return run("e2_main", [(f"{fam}|{p}", family(fam), spec(p)) for fam in TRAIN + HOLDOUT for p in pols], seeds=SEEDS)


def e2_learned():
    return run("e2_main", [(f"{fam}|learned", family(fam), spec("learned")) for fam in TRAIN + HOLDOUT], seeds=SEEDS)


def e2_gphh():
    return run("e2_main", [(f"{fam}|gphh", family(fam), spec("gphh")) for fam in TRAIN + HOLDOUT], seeds=SEEDS)


def e2_oracle():
    """the rollout expert costs about 1 s per decision, so it runs on the first 10 test
    seeds of each family; comparisons against it are paired on those seeds."""
    return run("e2_oracle", [(f"{fam}|rollout", family(fam), spec("rollout")) for fam in TRAIN + HOLDOUT], seeds=SEEDS[:10])


def e2b_learning_bakeoff():
    models = ["dagger_mlp", "dagger_attn", "ppo_attn", "dagger_ppo"]
    cases = [(f"{fam}|{m}", family(fam), {"policy": "learned", "model": m, "label": m})
             for fam in TRAIN + HOLDOUT for m in models if (ROOT / "models" / f"{m}.pt").exists()]
    return run("e2b_bakeoff", cases, seeds=SEEDS)


def e3_ablation():
    from harvest_swarm.telemetry.metrics import TERMS
    models = ["ablate_none", *[f"ablate_{t}" for t in TERMS]]
    cases = [(f"{fam}|{m}", family(fam), {"policy": "learned", "model": m, "label": m})
             for fam in TRAIN for m in models if (ROOT / "models" / f"{m}.pt").exists()]
    return run("e3_ablation", cases, seeds=SEEDS)


def e4_fleet():
    base = family("train_tight")
    cases = []
    for n in (1, 2, 3, 4, 5):
        cfg = set_path(base, "fleet.carts", n)
        for p in ("nearest", "auction", "gphh", "learned"):
            cases.append((f"carts={n}|{p}", cfg, spec(p)))
    rows = run("e4_fleet", cases, seeds=SEEDS)
    sweep = []
    for d in (500, 1500, 3000, 4500):
        cfg = set_path(base, "field.silo_road_m", d)
        for p in ("nearest", "auction", "learned"):
            sweep.append((f"road={d}|{p}", cfg, spec(p)))
    rows += run("e4_road", sweep, seeds=SEEDS)
    return rows


def e4b_fleet_grid():
    """amortised fleet sizing data: every family x cart count with the auction."""
    grid = []
    for fam in TRAIN + HOLDOUT:
        b = family(fam)
        for n in (1, 2, 3, 4, 5):
            grid.append((f"{fam}|carts={n}", set_path(b, "fleet.carts", n), spec("auction")))
    return run("e4_grid", grid, seeds=SEEDS[:10])


def e5_supervisor():
    cfg = family("disruption")
    cases = [(f"disruption|{m}", cfg, spec("auction", supervisor=m, label=f"auction+{m}")) for m in ("none", "rule", "llm", "llm_local")]
    return run("e5_supervisor", cases, seeds=SEEDS)


def e6_robustness():
    cases = []
    for drop in (0.0, 0.05, 0.2):
        cfg = set_path(family("train_medium"), "comm.drop_prob", drop)
        for p in ("auction", "learned"):
            cases.append((f"drop={drop}|{p}", cfg, spec(p)))
    return run("e6_robustness", cases, seeds=SEEDS)


def main():
    if os.environ.get("SKIP_TESTS") != "1":
        sh(sys.executable, "-m", "pytest", "-q")
    if os.environ.get("RETRAIN") == "1":
        train_all()
    out = {}
    for f in (e1_baseline_three_seeds, e2_rules, e2_learned, e2_gphh, e2_oracle, e2b_learning_bakeoff, e3_ablation, e4_fleet, e4b_fleet_grid, e5_supervisor, e6_robustness):
        print(f"== {f.__name__}", flush=True)
        out[f.__name__] = len(f())
    sh(sys.executable, "scripts/conflicts.py")
    sh(sys.executable, "scripts/analysis.py")
    write_json(RES / "reproduce_manifest.json", {"rows": out, "quick": QUICK, "seeds": SEEDS, "learned_model": LEARNED})
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
