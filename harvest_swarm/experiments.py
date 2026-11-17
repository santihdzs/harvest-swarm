"""experiment runner and statistics.

a job is (config, seed, policy spec). results are cached on disk keyed by the
config hash, policy spec and seed, so re-running `reproduce` only computes
what changed. every row carries the config hash so tables trace back to the
exact parameters.
"""
from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import stats

from .config import ROOT, config_hash, load_config
from .sim.engine import Simulation

RUNS = ROOT / "results" / "runs"
TEST_SEEDS = list(range(10000, 10020))


def _job(args):
    cfg, seed, spec = args
    import torch
    torch.set_num_threads(1)
    from .decision.dispatch import make_policy
    name = spec["policy"]
    kw = {k: v for k, v in spec.items() if k not in ("policy", "label", "supervisor")}
    policy = make_policy(name, cfg, **kw)
    sim = Simulation(cfg, seed=seed)
    t0 = time.perf_counter()
    if spec.get("supervisor"):
        from .supervisor.runner import run_supervised
        res = run_supervised(sim, policy, spec["supervisor"])
    else:
        res = sim.run(policy)
    wall = time.perf_counter() - t0
    res.pop("weights", None)
    res.update(label=spec.get("label", name), wall_s=wall,
               ms_per_decision=1000 * wall / max(1, res["decisions"]), cfg_hash=config_hash(cfg))
    return res


def _hash_files(paths) -> str:
    import hashlib
    h = hashlib.sha256()
    for p in paths:
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:10]


def code_version() -> str:
    """hash of everything that changes simulated outcomes for a given policy."""
    pkg = ROOT / "harvest_swarm"
    files = [pkg / "config.py"] + [p for d in ("world", "sim", "decision", "telemetry", "supervisor")
                                   for p in sorted((pkg / d).rglob("*.py")) if p.name != "agents.py"]
    return _hash_files(files)


CODE = code_version()


def _artefacts(spec) -> str:
    """learned and evolved policies also depend on their code and model files."""
    pkg, models = ROOT / "harvest_swarm", ROOT / "models"
    name = spec.get("policy")
    if name in ("learned", "bc", "dagger", "ppo", "mappo"):
        return _hash_files(sorted((pkg / "learn").rglob("*.py")) + [models / f"{spec.get('model', 'dagger_ppo')}.pt"])
    if spec.get("supervisor") in ("llm", "llm_local", "auto"):
        return _hash_files([pkg / "supervisor" / "agents.py"])
    if name in ("gphh", "selection_hh"):
        return _hash_files(sorted((pkg / "hh").rglob("*.py")) + [models / "gphh.json", models / "selection_hh.pkl"])
    return ""


def _key(cfg, seed, spec):
    return f"{CODE}{_artefacts(spec)}|{config_hash(cfg)}|{json.dumps(spec, sort_keys=True)}|{seed}"


def run(exp: str, cases: list[tuple[str, dict, dict]], seeds=TEST_SEEDS, workers: int | None = None) -> list[dict]:
    """cases: (case label, config, policy spec). returns one row per case and seed."""
    RUNS.mkdir(parents=True, exist_ok=True)
    cache_file = RUNS / f"{exp}.jsonl"
    cache = {}
    if cache_file.exists():
        for line in cache_file.read_text().splitlines():
            row = json.loads(line)
            cache[row["_key"]] = row
    todo, rows = [], []
    for case, cfg, spec in cases:
        for s in seeds:
            k = _key(cfg, s, spec)
            if k in cache:
                rows.append(dict(cache[k], case=case))
            else:
                todo.append((case, k, (cfg, s, spec)))
    if todo:
        workers = workers or max(1, (os.cpu_count() or 2) - 1)
        with ProcessPoolExecutor(workers) as ex, cache_file.open("a") as fh:
            for (case, k, _), res in zip(todo, ex.map(_job, [t[2] for t in todo])):
                res["_key"] = k
                res["case"] = case
                fh.write(json.dumps(res, default=float) + "\n")
                fh.flush()
                rows.append(res)
    return rows


def family(name: str, **over) -> dict:
    return load_config(f"scenarios/{name}.yaml", over or None)


# statistics

def ci95(x) -> tuple[float, float]:
    x = np.asarray(x, float)
    if len(x) < 2:
        return float(x.mean()), 0.0
    half = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / math.sqrt(len(x))
    return float(x.mean()), float(half)


def paired(a, b) -> dict:
    """paired comparison on the same seeds: mean diff, ci, wilcoxon and t-test p."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = a - b
    m, h = ci95(d)
    try:
        pw = float(stats.wilcoxon(a, b).pvalue) if np.any(d != 0) else 1.0
    except ValueError:
        pw = 1.0
    pt = float(stats.ttest_rel(a, b).pvalue) if np.any(d != 0) else 1.0
    rel = float(d.mean() / b.mean()) if b.mean() else 0.0
    dz = float(d.mean() / d.std(ddof=1)) if len(d) > 1 and d.std(ddof=1) > 0 else 0.0
    return {"diff": m, "ci": h, "rel": rel, "p_wilcoxon": pw, "p_t": pt, "cohen_dz": dz}


def holm(pvals: list[float]) -> list[float]:
    order = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj.tolist()


def by(rows, *keys):
    out = {}
    for r in rows:
        out.setdefault(tuple(r[k] for k in keys), []).append(r)
    for v in out.values():
        v.sort(key=lambda r: r["seed"])
    return out


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=float))
