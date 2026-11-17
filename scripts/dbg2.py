from collections import Counter
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
from harvest_swarm.sim.agents import State
cfg = load_config()
sim = Simulation(cfg, seed=1)
pol = make_policy("earliest_fill", cfg)
states = Counter()
prev = None
while not sim.done and sim.t < 20000:
    c = sim.next_decision()
    if c is not None:
        sim.apply(c, pol.decide(sim, c), "x"); continue
    before = {a.id:(a.pos, a.state.value, getattr(a,'task','')) for a in sim.agents}
    coll = sim.m["collisions"]
    sim.step()
    for h in sim.harvesters: states[(h.id, h.state.value)] += 1
    if sim.m["collisions"] != coll:
        print("COLLISION at", sim.t, before, {a.id:(a.pos, a.state.value) for a in sim.agents}, [r for r in sim.accountability if r.kind=="collision"])
print(states)
