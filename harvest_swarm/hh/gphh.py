"""generation hyper-heuristic: genetic programming evolves the dispatch priority
function (gphh, in the style of nguyen, mei and zhang 2017 for dynamic
scheduling; koza 1992; deap, fortin et al. 2012).

an individual is an expression over the candidate features (dispatch.FEATURES);
the cart takes the candidate with the highest priority. fitness is the mean J
of simulated harvests on training families, with common random numbers inside
a generation and fresh seeds every generation to avoid overfitting.
"""
from __future__ import annotations

import json
import operator
import random
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from deap import algorithms, base, creator, gp, tools

from ..config import ROOT, load_config
from ..decision.dispatch import FEATURES, features, liveness_guard
from ..sim.engine import Simulation

FAMILIES = ["train_medium", "train_tight", "train_clustered", "train_lshape"]
VAL_SEEDS = range(20000, 20005)
MODEL = ROOT / "models" / "gphh.json"


def _pdiv(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(np.abs(b) > 1e-6, a / np.where(np.abs(b) > 1e-6, b, 1.0), 1.0)


def _ifpos(a, b, c):
    return np.where(a > 0, b, c)


def make_pset() -> gp.PrimitiveSet:
    ps = gp.PrimitiveSet("PRIORITY", len(FEATURES))
    ps.renameArguments(**{f"ARG{i}": n for i, n in enumerate(FEATURES)})
    for fn, k in ((np.add, 2), (np.subtract, 2), (np.multiply, 2), (_pdiv, 2), (np.maximum, 2),
                  (np.minimum, 2), (np.negative, 1), (_ifpos, 3)):
        ps.addPrimitive(fn, k, name=getattr(fn, "__name__", str(fn)).strip("_"))
    for c in (0.5, 1.0, 2.0, 5.0):
        ps.addTerminal(c)
    return ps


PSET = make_pset()
if not hasattr(creator, "FitnessMin"):
    creator.create("FitnessMin", base.Fitness, weights=(-1.0,))
    creator.create("Individual", gp.PrimitiveTree, fitness=creator.FitnessMin)

# hand-written rules expressed in the grammar seed the initial population
SEEDS = [
    "add(multiply(is_silo, multiply(cart_fill, 5.0)), subtract(multiply(is_serve, h_fill), multiply(is_wait, 0.5)))",
    "add(multiply(is_silo, multiply(cart_fill, 2.0)), multiply(is_serve, subtract(1.0, eta)))",
    "add(multiply(is_silo, cart_fill), multiply(is_serve, negative(slack)))",
    "add(multiply(is_silo, subtract(cart_fill, 0.5)), multiply(is_serve, subtract(h_fill, ttf)))",
]


class GPPolicy:
    name = "gphh"

    def __init__(self, expr: str):
        self.expr = expr
        self.fn = gp.compile(gp.PrimitiveTree.from_string(expr, PSET), PSET)

    def scores(self, x: np.ndarray) -> np.ndarray:
        out = self.fn(*[x[:, i] for i in range(x.shape[1])])
        out = np.broadcast_to(np.asarray(out, float), (len(x),)).copy()
        out[~np.isfinite(out)] = -1e9
        return out

    def decide(self, sim, c):
        acts, x = features(sim, c)
        s = self.scores(x)
        i, guarded = liveness_guard(acts, x, int(np.argmax(s)), s)
        if guarded:
            sim.m["liveness_overrides"] = sim.m.get("liveness_overrides", 0) + 1
        return acts[i]


def _eval_job(args):
    expr, fam, seed, max_hours = args
    cfg = load_config(f"scenarios/{fam}.yaml", {"sim": {"max_hours": max_hours}})
    return Simulation(cfg, seed=seed).run(GPPolicy(expr))["J"]


def evolve(pop_size=40, generations=15, episodes=8, workers=8, seed=0, max_hours=10) -> dict:
    random.seed(seed)
    np.random.seed(seed)
    tb = base.Toolbox()
    tb.register("expr", gp.genHalfAndHalf, pset=PSET, min_=1, max_=4)
    tb.register("individual", tools.initIterate, creator.Individual, tb.expr)
    tb.register("population", tools.initRepeat, list, tb.individual)
    tb.register("select", tools.selTournament, tournsize=3)
    tb.register("mate", gp.cxOnePoint)
    tb.register("expr_mut", gp.genFull, min_=0, max_=2)
    tb.register("mutate", gp.mutUniform, expr=tb.expr_mut, pset=PSET)
    limit = gp.staticLimit(key=operator.attrgetter("height"), max_value=8)
    tb.decorate("mate", limit)
    tb.decorate("mutate", limit)

    pop = tb.population(n=pop_size - len(SEEDS))
    pop += [creator.Individual(gp.PrimitiveTree.from_string(s, PSET)) for s in SEEDS]
    hof = tools.HallOfFame(5)
    curve = []
    t0 = time.time()
    with ProcessPoolExecutor(workers) as ex:
        def evaluate_all(inds, gen):
            seeds = [(FAMILIES[k % len(FAMILIES)], 30_000 + gen * 100 + k) for k in range(episodes)]
            jobs = [(str(ind), f, s, max_hours) for ind in inds for f, s in seeds]
            js = list(ex.map(_eval_job, jobs, chunksize=4))
            for i, ind in enumerate(inds):
                ind.fitness.values = (float(np.mean(js[i * episodes:(i + 1) * episodes])),)

        for gen in range(generations):
            if gen == 0:
                evaluate_all(pop, gen)
            else:
                off = algorithms.varAnd(tb.select(pop, len(pop)), tb, cxpb=0.6, mutpb=0.3)
                elite = tools.selBest(pop, 2)
                evaluate_all(off + elite, gen)       # elites re-scored on this generation's seeds
                pop = tools.selBest(off + elite, pop_size)
            hof.update(pop)
            fits = [ind.fitness.values[0] for ind in pop]
            curve.append({"gen": gen, "best": float(np.min(fits)), "mean": float(np.mean(fits)),
                          "best_size": len(tools.selBest(pop, 1)[0]), "elapsed_s": time.time() - t0})
            print(json.dumps(curve[-1]), flush=True)
        # model selection on validation seeds
        cands = [str(h) for h in hof]
        jobs = [(e, f, s, max_hours) for e in cands for f in FAMILIES for s in VAL_SEEDS]
        js = list(ex.map(_eval_job, jobs, chunksize=4))
    n = len(FAMILIES) * len(VAL_SEEDS)
    val = [float(np.mean(js[i * n:(i + 1) * n])) for i in range(len(cands))]
    best = cands[int(np.argmin(val))]
    meta = {"expr": best, "val_J": min(val), "hall_of_fame": dict(zip(cands, val)), "curve": curve,
            "pop_size": pop_size, "generations": generations, "episodes": episodes, "seed": seed,
            "train_seconds": time.time() - t0, "families": FAMILIES}
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(meta, indent=2))
    (ROOT / "results" / "training").mkdir(parents=True, exist_ok=True)
    (ROOT / "results" / "training" / "gphh.json").write_text(json.dumps(meta, indent=2))
    return meta


def load_gphh(cfg=None, **_):
    return GPPolicy(json.loads(MODEL.read_text())["expr"])


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--pop", type=int, default=40)
    ap.add_argument("--gens", type=int, default=15)
    ap.add_argument("--episodes", type=int, default=8)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-hours", type=float, default=6.0)
    a = ap.parse_args()
    evolve(a.pop, a.gens, a.episodes, a.workers, max_hours=a.max_hours)
