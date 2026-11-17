import sys, time
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
cfg = load_config(sys.argv[1] if len(sys.argv) > 1 else "base.yaml")
keys = ["completed","T_h","W_idle_h","E_fuel_l","N_double","loads","N_collision","shield_blocks","coverage","J","decisions","trampled_kg","operators","J_idle","J_time","J_labour","J_fuel","J_crop","J_soil","J_distance"]
for name in ["random","nearest", "fullest", "earliest_fill", "auction"]:
    for seed in (1,2):
        t0 = time.time()
        sim = Simulation(cfg, seed=seed)
        r = sim.run(make_policy(name, cfg))
        print(name, seed, f"{time.time()-t0:.2f}s", {k: (round(r[k],1) if isinstance(r[k],float) else r[k]) for k in keys})
