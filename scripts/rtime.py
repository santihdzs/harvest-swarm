import time, cProfile, pstats
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
from harvest_swarm.decision.rollout import RolloutPolicy
cfg = load_config("scenarios/train_tight.yaml")
sim = Simulation(cfg, seed=0)
base = make_policy("nearest", cfg)
sim.run(base, max_ticks=500)
c = sim.next_decision()
while c is None:
    sim.step(); c = sim.next_decision()
ro = RolloutPolicy(cfg, horizon=300)
acts = sim.candidates(c)
t0=time.time()
cProfile.run("sc = ro.evaluate(sim, c, acts)", "/tmp/r.prof")
print(len(acts), sc, time.time()-t0)
pstats.Stats("/tmp/r.prof").sort_stats("cumtime").print_stats(15)
