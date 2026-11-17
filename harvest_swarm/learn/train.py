"""training for the learned dispatch policies.

- bc: behaviour cloning of the rollout expert (ross et al.: suffers from
  compounding error, kept as a baseline)
- dagger: dataset aggregation (ross, gordon, bagnell 2011). the learner drives
  with probability 1 - beta_i, the expert labels every visited state
- ppo: mappo-style ppo with parameter sharing across carts, a centralised
  critic and semi-mdp gae (discount gamma ** elapsed_ticks)
- ppo fine-tuning from a dagger actor (init=...)

every run writes its curve to results/training/<name>.json and the actor to
models/<name>.pt together with the seeds, families and hyperparameters.
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import torch
from torch import nn

from ..config import ROOT, load_config
from ..decision.rollout import RolloutPolicy
from ..telemetry.metrics import TERMS, summarize
from ..decision.dispatch import liveness_guard
from .env import DispatchEnv
from .nets import Actor, Critic, batch_obs
from .policy import load_actor, resid_choice, save_actor

FAMILIES = ["train_medium", "train_tight", "train_clustered", "train_lshape"]
VAL_SEEDS = range(20000, 20005)
OUT = ROOT / "results" / "training"


def _init_worker():
    torch.set_num_threads(1)


def _actor_from(job):
    if job.get("actor_state") is None:
        return None
    a = Actor(**job["arch"])
    a.load_state_dict(job["actor_state"])
    return a.eval()


@torch.no_grad()
def _logits(actor, obs):
    x = torch.as_tensor(obs["cand"]).unsqueeze(0)
    m = torch.ones(1, len(obs["cand"]), dtype=torch.bool)
    return actor(x, m)[0]


def episode(job: dict):
    """one episode in a worker process. returns (steps, outcome)."""
    torch.set_num_threads(1)
    cfg = load_config(f"scenarios/{job['family']}.yaml")
    env = DispatchEnv(cfg, job["seed"])
    actor = _actor_from(job)
    mode = job["mode"]
    expert = None
    if mode in ("expert", "dagger"):
        expert = RolloutPolicy(cfg, base=job.get("base", "nearest"), horizon=job.get("horizon") or None)
    rng = np.random.default_rng(job.get("sample_seed", 0))
    steps = []
    t0 = time.time()
    while not env.done:
        obs = env.obs()
        n = len(env.acts)
        label, logp, q = None, 0.0, None
        if expert is not None:
            q = np.zeros(1) if n == 1 else expert.evaluate(env.sim, env.cart, env.acts)
            label = int(np.argmin(q))
        if mode == "expert" or (mode == "dagger" and (actor is None or rng.random() < job["beta"])):
            a = label
        elif mode == "ppo":
            lg = _logits(actor, obs)
            p = torch.softmax(lg, 0).numpy().astype(np.float64)
            a = int(rng.choice(n, p=p / p.sum()))
            a, _ = liveness_guard(env.acts, obs["cand"], a, lg.numpy())
            logp = float(torch.log_softmax(lg, 0)[a])
        else:
            lg = _logits(actor, obs).numpy()
            pick = resid_choice(lg, obs["cand"], job.get("margin", 0.0)) if job.get("head") == "regret" else int(np.argmax(lg))
            a, _ = liveness_guard(env.acts, obs["cand"], pick, lg)
        r, dt = env.step(a)
        steps.append({"obs": obs, "a": a, "label": label, "q": q, "logp": logp, "r": r, "dt": dt})
    s = summarize(env.sim)
    out = {k: s[k] for k in ("J", "W_idle_h", "T_h", "completed", "N_collision")}
    out.update(family=job["family"], seed=job["seed"], wall_s=time.time() - t0, decisions=len(steps))
    return steps, out


def run_jobs(jobs, workers):
    with ProcessPoolExecutor(workers, initializer=_init_worker) as ex:
        return list(ex.map(episode, jobs))


def evaluate(actor, arch, workers, seeds=VAL_SEEDS, families=FAMILIES, head="policy", margin=0.0) -> dict:
    jobs = [{"family": f, "seed": s, "mode": "greedy", "actor_state": actor.state_dict(), "arch": arch,
             "head": head, "margin": margin} for f in families for s in seeds]
    res = [o for _, o in run_jobs(jobs, workers)]
    return {"J": float(np.mean([r["J"] for r in res])), "W_idle_h": float(np.mean([r["W_idle_h"] for r in res])),
            "per_family": {f: float(np.mean([r["J"] for r in res if r["family"] == f])) for f in families}}


TAU = 300.0   # mxn; cost gaps well below this count as ties


def soft_target(q: np.ndarray) -> np.ndarray:
    """aggrevate-style target from the expert's cost-to-go of every action."""
    z = -(q - q.min()) / TAU
    e = np.exp(z - z.max())
    return e / e.sum()


def fit_supervised(actor, data, epochs, lr=1e-3, batch=256, seed=0):
    torch.manual_seed(seed)
    opt = torch.optim.Adam(actor.parameters(), lr=lr)
    actor.train()
    rng = np.random.default_rng(seed)
    losses = []
    for _ in range(epochs):
        idx = rng.permutation(len(data))
        tot = 0.0
        for i in range(0, len(idx), batch):
            chunk = [data[j] for j in idx[i:i + batch]]
            b = batch_obs([d["obs"] for d in chunk])
            width = b["cand"].shape[1]
            tgt = torch.zeros(len(chunk), width)
            for i, d in enumerate(chunk):
                tgt[i, :len(d["q"])] = torch.as_tensor(soft_target(np.asarray(d["q"], float)))
            logp = torch.log_softmax(actor(b["cand"], b["cmask"]), -1)
            loss = -(tgt * logp.masked_fill(~b["cmask"], 0)).sum(-1).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss.detach()) * len(chunk)
        losses.append(tot / len(data))
    actor.eval()
    return losses


def train_imitation(name: str, arch: dict, *, iters: int, episodes: int, epochs: int, horizon: int,
                    dagger: bool, workers: int, seed: int = 0) -> dict:
    torch.manual_seed(seed)
    actor = Actor(**arch)
    data, curve = [], []
    best = (float("inf"), None, -1)
    t_start = time.time()
    for it in range(iters):
        beta = 1.0 if (it == 0 or not dagger) else 0.5 ** it
        jobs = [{"family": FAMILIES[k % len(FAMILIES)], "seed": seed * 100_000 + it * 1000 + k, "mode": "dagger",
                 "actor_state": None if (it == 0 or not dagger) else actor.state_dict(), "arch": arch,
                 "beta": beta, "horizon": horizon, "sample_seed": it * 1000 + k} for k in range(episodes)]
        t0 = time.time()
        results = run_jobs(jobs, workers)
        for steps, _ in results:
            data.extend(s for s in steps if s["label"] is not None and len(s["obs"]["cand"]) > 1)
        collect_s = time.time() - t0
        losses = fit_supervised(actor, data, epochs, seed=seed + it)
        val = evaluate(actor, arch, workers)
        curve.append({"iter": it, "beta": beta, "samples": len(data), "loss": losses[-1],
                      "rollout_J": float(np.mean([o["J"] for _, o in results])), "val_J": val["J"],
                      "val_W": val["W_idle_h"], "collect_s": collect_s, "elapsed_s": time.time() - t_start})
        print(json.dumps(curve[-1]), flush=True)
        if val["J"] < best[0]:
            import copy
            best = (val["J"], copy.deepcopy(actor.state_dict()), it)
    # dagger's guarantee is for the best policy in the sequence, so keep the best on validation
    actor.load_state_dict(best[1])
    meta = {"method": "dagger" if dagger else "bc", "selected_iter": best[2], "loss": f"aggrevate soft targets, tau={TAU}", "arch": arch, "families": FAMILIES, "iters": iters,
            "episodes_per_iter": episodes, "epochs": epochs, "expert": f"rollout(nearest, H={horizon or 'full'})",
            "seed": seed, "train_seconds": time.time() - t_start, "curve": curve}
    save_actor(actor, name, meta)
    _write(name, meta)
    import pickle
    with (OUT / f"{name}_data.pkl").open("wb") as fh:
        pickle.dump([{"cand": d["obs"]["cand"], "label": d["label"], "q": d["q"]} for d in data], fh)
    return meta


def fit_regret(actor, data, epochs, lr=1e-3, batch=256, seed=0, clip=5.0):
    """regress each candidate's gain over the base rule's pick, (Q_base - Q_a) / 1000."""
    torch.manual_seed(seed)
    opt = torch.optim.Adam(actor.parameters(), lr=lr)
    actor.train()
    rng = np.random.default_rng(seed)
    losses = []
    for _ in range(epochs):
        idx = rng.permutation(len(data))
        tot = 0.0
        for i in range(0, len(idx), batch):
            chunk = [data[j] for j in idx[i:i + batch]]
            b = batch_obs([{"cand": d["cand"], "htok": np.zeros((1, 8), np.float32), "ctok": np.zeros((1, 9), np.float32),
                            "g": np.zeros(5, np.float32)} for d in chunk])
            width = b["cand"].shape[1]
            tgt = torch.zeros(len(chunk), width)
            for k, d in enumerate(chunk):
                q = np.asarray(d["q"], float)
                base = int(np.argmax(d["cand"][:, 17]))
                tgt[k, :len(q)] = torch.as_tensor(np.clip((q[base] - q) / 1000.0, -clip, clip))
            pred = actor(b["cand"], b["cmask"]).masked_fill(~b["cmask"], 0.0)
            loss = (nn.functional.huber_loss(pred, tgt, reduction="none") * b["cmask"]).sum() / b["cmask"].sum()
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss.detach()) * len(chunk)
        losses.append(tot / len(data))
    actor.eval()
    return losses


def train_resid(name: str, arch: dict, *, data_file: str, iters: int, episodes: int, epochs: int, workers: int,
                margin: float = 0.3, seed: int = 0) -> dict:
    """conservative residual improvement: regret regression on the aggregated dagger
    dataset, then further dagger iterations driven by the residual learner."""
    import pickle
    torch.manual_seed(seed)
    data = pickle.loads((OUT / data_file).read_bytes())
    data = [d for d in data if d.get("q") is not None and len(d["cand"]) > 1]
    actor = Actor(**arch)
    curve, best = [], (float("inf"), None, -1)
    t_start = time.time()
    for it in range(iters + 1):
        if it > 0:
            jobs = [{"family": FAMILIES[k % len(FAMILIES)], "seed": seed * 100_000 + 70_000 + it * 1000 + k, "mode": "dagger",
                     "actor_state": actor.state_dict(), "arch": arch, "beta": 0.0, "head": "regret", "margin": margin,
                     "sample_seed": it * 1000 + k} for k in range(episodes)]
            for steps, _ in run_jobs(jobs, workers):
                data.extend({"cand": s["obs"]["cand"], "label": s["label"], "q": s["q"]} for s in steps
                            if s["q"] is not None and len(s["obs"]["cand"]) > 1)
        losses = fit_regret(actor, data, epochs, seed=seed + it)
        val = evaluate(actor, arch, workers, head="regret", margin=margin)
        curve.append({"iter": it, "samples": len(data), "loss": losses[-1], "val_J": val["J"], "val_W": val["W_idle_h"],
                      "elapsed_s": time.time() - t_start})
        print(json.dumps(curve[-1]), flush=True)
        if val["J"] < best[0]:
            import copy
            best = (val["J"], copy.deepcopy(actor.state_dict()), it)
    actor.load_state_dict(best[1])
    meta = {"method": "dagger_resid", "head": "regret", "margin": margin, "selected_iter": best[2], "arch": arch,
            "families": FAMILIES, "base_data": data_file, "iters": iters, "episodes_per_iter": episodes, "epochs": epochs,
            "seed": seed, "train_seconds": time.time() - t_start, "curve": curve}
    save_actor(actor, name, meta)
    _write(name, meta)
    return meta


def gae(steps, values, last_done, gamma, lam, mask):
    rewards = np.array([float(np.dot(s["r"], mask)) for s in steps])
    dts = np.array([s["dt"] for s in steps], dtype=float)
    adv = np.zeros(len(steps))
    nxt_v, nxt_a = 0.0, 0.0
    for i in reversed(range(len(steps))):
        g = gamma ** dts[i]
        terminal = i == len(steps) - 1
        v_next = 0.0 if terminal else values[i + 1]
        delta = rewards[i] + g * v_next - values[i]
        nxt_a = delta + (0.0 if terminal else g * lam * nxt_a)
        adv[i] = nxt_a
    return adv, adv + np.asarray(values)


def train_ppo(name: str, arch: dict, *, iters: int, episodes: int, workers: int, seed: int = 0,
              init: str | None = None, reward_mask: dict | None = None, lr: float = 3e-4,
              gamma: float = 0.9995, lam: float = 0.95, clip: float = 0.2, epochs: int = 4,
              ent: float = 0.01, eval_every: int = 5) -> dict:
    torch.manual_seed(seed)
    if init:
        actor, _ = load_actor(init)
    else:
        actor = Actor(**arch)
    critic = Critic()
    opt = torch.optim.Adam([*actor.parameters(), *critic.parameters()], lr=lr)
    mask = np.array([float((reward_mask or {}).get(k, 1.0)) for k in TERMS])
    curve = []
    t_start = time.time()
    for it in range(iters):
        jobs = [{"family": FAMILIES[k % len(FAMILIES)], "seed": seed * 100_000 + 50_000 + it * 100 + k,
                 "mode": "ppo", "actor_state": actor.state_dict(), "arch": arch,
                 "sample_seed": seed * 7919 + it * 100 + k} for k in range(episodes)]
        results = run_jobs(jobs, workers)
        batch_steps, adv_all, ret_all = [], [], []
        for steps, _ in results:
            if not steps:
                continue
            b = batch_obs([s["obs"] for s in steps])
            with torch.no_grad():
                v = critic(b["htok"], b["hmask"], b["ctok"], b["ctmask"], b["g"]).numpy()
            adv, ret = gae(steps, v, True, gamma, lam, mask)
            batch_steps += steps
            adv_all.append(adv)
            ret_all.append(ret)
        adv = np.concatenate(adv_all)
        ret = np.concatenate(ret_all)
        adv = (adv - adv.mean()) / (adv.std() + 1e-8)
        acts = torch.tensor([s["a"] for s in batch_steps])
        old_logp = torch.tensor([s["logp"] for s in batch_steps], dtype=torch.float32)
        adv_t = torch.tensor(adv, dtype=torch.float32)
        ret_t = torch.tensor(ret, dtype=torch.float32)
        rng = np.random.default_rng(seed + it)
        for _ in range(epochs):
            idx = rng.permutation(len(batch_steps))
            for i in range(0, len(idx), 256):
                j = idx[i:i + 256]
                b = batch_obs([batch_steps[k]["obs"] for k in j])
                logits = actor(b["cand"], b["cmask"])
                logp_all = torch.log_softmax(logits, -1)
                logp = logp_all.gather(1, acts[j].unsqueeze(1)).squeeze(1)
                ratio = torch.exp(logp - old_logp[j])
                pg = -torch.min(ratio * adv_t[j], torch.clamp(ratio, 1 - clip, 1 + clip) * adv_t[j]).mean()
                p_all = torch.softmax(logits, -1)
                entropy = -(p_all * logp_all.masked_fill(~b["cmask"], 0)).sum(-1).mean()
                v = critic(b["htok"], b["hmask"], b["ctok"], b["ctmask"], b["g"])
                vloss = nn.functional.mse_loss(v, ret_t[j])
                loss = pg + 0.5 * vloss - ent * entropy
                opt.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_([*actor.parameters(), *critic.parameters()], 0.5)
                opt.step()
        row = {"iter": it, "train_J": float(np.mean([o["J"] for _, o in results])),
               "train_W": float(np.mean([o["W_idle_h"] for _, o in results])),
               "return": float(np.mean([sum(float(np.dot(s["r"], mask)) for s in st) for st, _ in results])),
               "elapsed_s": time.time() - t_start}
        if eval_every and (it % eval_every == eval_every - 1 or it == iters - 1):
            val = evaluate(actor.eval(), arch, workers)
            row.update(val_J=val["J"], val_W=val["W_idle_h"])
        curve.append(row)
        print(json.dumps(row), flush=True)
    meta = {"method": "ppo" + ("_finetune" if init else ""), "arch": arch, "init": init, "families": FAMILIES,
            "iters": iters, "episodes_per_iter": episodes, "lr": lr, "gamma_per_tick": gamma, "lam": lam,
            "clip": clip, "reward_mask": dict(zip(TERMS, mask.tolist())), "seed": seed,
            "train_seconds": time.time() - t_start, "curve": curve}
    save_actor(actor.eval(), name, meta)
    _write(name, meta)
    return meta


def _write(name, meta):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(meta, indent=2, default=str))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="harvest_swarm.learn.train")
    ap.add_argument("method", choices=["bc", "dagger", "ppo", "resid"])
    ap.add_argument("--data", default="dagger_attn_data.pkl")
    ap.add_argument("--margin", type=float, default=0.3)
    ap.add_argument("--name", required=True)
    ap.add_argument("--attention", type=int, default=1)
    ap.add_argument("--iters", type=int, default=4)
    ap.add_argument("--episodes", type=int, default=24)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--horizon", type=int, default=0, help="0 = full-length rollouts")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--init", default=None)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--drop-term", default=None, help="reward ablation: zero this J term")
    a = ap.parse_args(argv)
    arch = {"attention": bool(a.attention)}
    if a.method == "resid":
        train_resid(a.name, arch, data_file=a.data, iters=a.iters, episodes=a.episodes, epochs=a.epochs,
                    workers=a.workers, margin=a.margin, seed=a.seed)
    elif a.method in ("bc", "dagger"):
        train_imitation(a.name, arch, iters=a.iters, episodes=a.episodes, epochs=a.epochs,
                        horizon=a.horizon, dagger=a.method == "dagger", workers=a.workers, seed=a.seed)
    else:
        mask = {a.drop_term: 0.0} if a.drop_term else None
        train_ppo(a.name, arch, iters=a.iters, episodes=a.episodes, workers=a.workers, seed=a.seed,
                  init=a.init, reward_mask=mask, lr=a.lr)


if __name__ == "__main__":
    main()
