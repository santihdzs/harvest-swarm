import sys
from collections import Counter
import numpy as np
from harvest_swarm.config import load_config
from harvest_swarm.learn.env import DispatchEnv
from harvest_swarm.decision.rollout import RolloutPolicy
from harvest_swarm.decision.dispatch import make_policy, features
fam = sys.argv[1]
cfg = load_config(f"scenarios/{fam}.yaml")
env = DispatchEnv(cfg, 20001)
ex = RolloutPolicy(cfg)
near = make_policy("nearest", cfg)
agree = Counter(); pairs = Counter(); gaps = []
while not env.done:
    acts = env.acts; x = env.x
    q = ex.evaluate(env.sim, env.cart, acts) if len(acts) > 1 else np.zeros(1)
    e = int(np.argmin(q)); n = int(np.argmax(near.scores(x)))
    gap = q[n] - q[e]
    pairs[(acts[e].kind, acts[n].kind)] += 1
    agree[e == n] += 1
    if e != n: gaps.append((acts[e].kind, acts[n].kind, round(gap), round(x[0,7],2), [round(v,2) for v in x[e][[3,4,5,6]]] if acts[e].kind=="serve" else None))
    env.step(e)
print(fam, "agree", dict(agree), "pairs(expert,nearest)", dict(pairs))
gaps.sort(key=lambda g: -g[2]); print("largest gaps", gaps[:12]); print("sum gap", sum(g[2] for g in gaps), "final J", round(env.prev_j.sum()))
