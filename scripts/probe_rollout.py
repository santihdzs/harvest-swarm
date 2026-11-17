import sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from harvest_swarm.config import load_config
from harvest_swarm.sim.engine import Simulation
from harvest_swarm.decision.dispatch import make_policy
from harvest_swarm.decision.rollout import RolloutPolicy
FAM = sys.argv[1] if len(sys.argv) > 1 else "train_tight"
cfg = load_config(f"scenarios/{FAM}.yaml")
def job(args):
    seed, name, H = args
    t0 = time.time()
    pol = RolloutPolicy(cfg, base="nearest", horizon=H) if name == "rollout" else make_policy(name, cfg)
    r = Simulation(cfg, seed=seed).run(pol)
    return seed, name, H, round(r["J"]), round(r["W_idle_h"], 2), round(r["T_h"], 2), round(time.time()-t0, 1)
if __name__ == "__main__":
    jobs = [(s, n, H) for s in range(6) for n, H in (("rollout", None),)]
    with ProcessPoolExecutor(9) as ex:
        for f in as_completed([ex.submit(job, j) for j in jobs]):
            print(f.result(), flush=True)
