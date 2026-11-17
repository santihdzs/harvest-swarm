import sys
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy, features
cfg = load_config()
sim = Simulation(cfg, seed=int(sys.argv[2]))
pol = make_policy(sys.argv[1], cfg)
sim.run(pol, max_ticks=3000)
f=sim.field
for a in sim.agents: print(a.id, a.state.value, getattr(a,'task',''), round(a.load_kg), f.rc(a.pos) if a.pos>=0 else None, getattr(a,'serve',None), getattr(a,'server',None), getattr(a,'off_phase',''), getattr(a,'route_i',None), len(getattr(a,'route',[])), a.decide_at if hasattr(a,'decide_at') else '')
for c in sim.carts:
    if c.task in ('idle','wait'):
        acts,x=features(sim,c); print(c.id, acts, x.round(2))
print("gate", f.rc(f.gate), "occ", {f.rc(k):v for k,v in sim.occ.items()})
