import time, numpy as np
from harvest_swarm.config import load_config, set_path
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
base = load_config("scenarios/train_tight.yaml")
for w in (1.0, 1.5, 2.0, 3.0):
    cfg = set_path(base, "planning.astar_weight", w)
    t0=time.time(); J=[]; Wi=[]
    for seed in range(4):
        r = Simulation(cfg, seed=seed).run(make_policy("nearest", cfg)); J.append(r["J"]); Wi.append(r["W_idle_h"])
    print(w, round(time.time()-t0,2), round(np.mean(J)), round(np.mean(Wi),2))
