import pickle, numpy as np, torch
from harvest_swarm.learn.nets import Actor
from harvest_swarm.learn.train import fit_regret, OUT
torch.set_num_threads(4)
data = [d for d in pickle.loads((OUT / "dagger_attn_data.pkl").read_bytes()) if d.get("q") is not None and len(d["cand"]) > 1]
rng = np.random.default_rng(0); idx = rng.permutation(len(data)); cut = int(0.8 * len(data))
tr = [data[i] for i in idx[:cut]]; te = [data[i] for i in idx[cut:]]
gains = []
for d in data:
    q = np.asarray(d["q"]); b = int(np.argmax(d["cand"][:, 17])); gains.append((q[b] - q.min()) / 1000)
gains = np.array(gains)
print("n", len(data), "share of states where expert beats base by >0.1k:", round(np.mean(gains > 0.1), 3), "mean best gain", round(gains.mean(), 3), "p90", round(np.quantile(gains, .9), 2))
for attn in (True, False):
    a = Actor(attention=attn); fit_regret(a, tr, 40)
    with torch.no_grad():
        rows = []
        for d in te:
            x = torch.as_tensor(d["cand"]).unsqueeze(0); m = torch.ones(1, len(d["cand"]), dtype=torch.bool)
            p = a(x, m)[0].numpy(); q = np.asarray(d["q"]); b = int(np.argmax(d["cand"][:, 17]))
            true = (q[b] - q) / 1000
            best = int(np.argmax(p)); rows.append((p[best] - p[b], true[best], true.max()))
    rows = np.array(rows)
    for margin in (0.0, 0.3, 1.0, 2.0, 3.0):
        dev = rows[:, 0] > margin
        print("attn" if attn else "mlp ", "margin", margin, "deviate", round(dev.mean(), 3), "mean realized gain/state", round(np.where(dev, rows[:, 1], 0).mean(), 3),
              "bad deviations", round(np.mean(dev & (rows[:, 1] < 0)), 3), "oracle gain/state", round(rows[:, 2].mean(), 3))
