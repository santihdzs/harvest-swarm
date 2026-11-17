import time, cProfile, pstats
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
cfg = load_config()
sim = Simulation(cfg, seed=1)
pol = make_policy("nearest", cfg)
t0=time.time()
cProfile.run("r = sim.run(pol, max_ticks=600)", "/tmp/hs.prof")
print("t", sim.t, time.time()-t0, "decisions", sim.m["decisions"])
print({a.id:(a.state.value,a.task if hasattr(a,'task') else '',round(a.load_kg)) for a in sim.agents})
pstats.Stats("/tmp/hs.prof").sort_stats("cumtime").print_stats(12)
