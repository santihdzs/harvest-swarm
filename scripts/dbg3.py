from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
from harvest_swarm.sim.agents import State
cfg = load_config()
sim = Simulation(cfg, seed=1)
pol = make_policy("auction", cfg)
last=None
while not sim.done and sim.t < 900:
    c = sim.next_decision()
    if c is not None:
        a=pol.decide(sim, c); print(sim.t, "DECIDE", c.id, a, round(c.load_kg)); sim.apply(c, a, "x"); continue
    sim.step()
    snap = tuple((a.id, a.state.value, getattr(a,'task','')) for a in sim.agents)
    if snap != last:
        print(sim.t, [(a.id, a.state.value, getattr(a,'task',''), round(a.load_kg), a.pos, getattr(a,'off_phase','')) for a in sim.agents]); last=snap
