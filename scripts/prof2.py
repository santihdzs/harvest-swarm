import time, cProfile, pstats
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
cfg = load_config("scenarios/train_tight.yaml")
sim = Simulation(cfg, seed=1)
pol = make_policy("nearest", cfg)
t0=time.time()
cProfile.run("r = sim.run(pol)", "/tmp/hs2.prof")
print("ticks", sim.t, "s", round(time.time()-t0,2), "decisions", sim.m["decisions"], "ms/tick", round(1000*(time.time()-t0)/sim.t,3))
pstats.Stats("/tmp/hs2.prof").sort_stats("tottime").print_stats(14)
