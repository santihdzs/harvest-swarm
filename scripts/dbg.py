import time
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
cfg = load_config()
sim = Simulation(cfg, seed=1)
import sys; pol = make_policy(sys.argv[1], cfg)
t0=time.time()
for cap in range(2000, 24001, 2000):
    sim.run(pol, max_ticks=cap)
    print(sim.t, f"{time.time()-t0:.1f}s", "crop", sim.field.crop_remaining(), {a.id:(a.state.value,getattr(a,'task',''),round(a.load_kg), a.pos) for a in sim.agents}, sim.done, flush=True)
    if sim.done: break
