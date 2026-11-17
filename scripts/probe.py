import sys, time
import numpy as np
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
over = eval(sys.argv[1])
cfg = load_config(sys.argv[2] if len(sys.argv) > 2 else "base.yaml", over)
for name in ["random","nearest","fullest","earliest_fill","auction"]:
    J=[];W=[];T=[];t0=time.time()
    for seed in range(6):
        r = Simulation(cfg, seed=seed).run(make_policy(name, cfg))
        J.append(r["J"]);W.append(r["W_idle_h"]);T.append(r["T_h"])
        assert r["N_collision"]==0
    print(f"{name:14s} J={np.mean(J):9.0f}±{np.std(J):6.0f} W={np.mean(W):.2f} T={np.mean(T):.2f} ({time.time()-t0:.1f}s)")
