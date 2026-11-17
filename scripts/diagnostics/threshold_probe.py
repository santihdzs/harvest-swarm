import itertools, numpy as np
from concurrent.futures import ProcessPoolExecutor
from harvest_swarm.config import load_config, set_path
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
def job(a):
    fam, rq, sf, seed = a
    cfg = set_path(set_path(load_config(f"scenarios/{fam}.yaml"), "policy.request_frac", rq), "policy.silo_frac", sf)
    return fam, rq, sf, Simulation(cfg, seed).run(make_policy("nearest", cfg))["J"]
if __name__ == "__main__":
    fams = ["train_tight", "train_medium"]
    grid = [(f, rq, sf, s) for f in fams for rq in (0.0, 0.2, 0.4, 0.6, 0.8) for sf in (0.7, 0.85, 0.95, 1.0) for s in range(20000, 20005)]
    with ProcessPoolExecutor(5) as ex: res = list(ex.map(job, grid, chunksize=4))
    for f in fams:
        tab = {}
        for fam, rq, sf, J in res:
            if fam == f: tab.setdefault((rq, sf), []).append(J)
        base = np.mean(tab[(0.6, 0.85)])
        best = min(tab, key=lambda k: np.mean(tab[k]))
        print(f, "default", round(base), "best", best, round(np.mean(tab[best])), f"{100*(np.mean(tab[best])/base-1):+.1f}%")
        print("  ", {k: round(np.mean(v)/1000,1) for k, v in sorted(tab.items())})
