"""tables and figures for the paper and slides, from results/runs and results/training.

colours follow the loom palette (notebooks/loom.mplstyle) and are fixed per
method across every figure: nearest blue, auction orange, learned accent
purple, oracle coral, gp green.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harvest_swarm.experiments import ci95, holm, paired  # noqa: E402
from harvest_swarm.telemetry.metrics import TERMS  # noqa: E402

FIG = ROOT / "paper" / "figures"
TAB = ROOT / "paper" / "tables"
RUNS = ROOT / "results" / "runs"
TRAINING = ROOT / "results" / "training"
FIG.mkdir(parents=True, exist_ok=True)
TAB.mkdir(parents=True, exist_ok=True)

plt.style.use(str(ROOT / "notebooks" / "loom.mplstyle"))
try:
    _f = plt.figure()
    _f.text(0.5, 0.5, r"$J$")
    _f.canvas.draw()
except Exception:
    plt.rcParams["text.usetex"] = False
finally:
    plt.close("all")

COL = {"random": "#d9d9d9", "nearest": "#80b1d3", "fullest": "#bebada", "earliest_fill": "#8dd3c7",
       "auction": "#fdb462", "gphh": "#b3de69", "selection_hh": "#ccebc5", "learned": "#bc80bd",
       "dagger_attn": "#bc80bd", "rollout": "#fb8072", "bc_attn": "#fccde5", "dagger_mlp": "#bebada",
       "ppo_attn": "#ffed6f", "dagger_ppo": "#8dd3c7"}
TERM_COL = {"time": "#bc80bd", "distance": "#fb8072", "collision": "#d9d9d9", "idle": "#fdb462",
            "fuel": "#80b1d3", "soil": "#bebada", "labour": "#8dd3c7", "crop": "#b3de69"}
LABEL = {"random": "aleatoria", "nearest": "más cercana", "fullest": "más llena", "earliest_fill": "llenado más próximo",
         "auction": "subasta", "gphh": "GPHH", "selection_hh": "HH de selección", "learned": "aprendida (DAgger+MAPPO)",
         "rollout": "oráculo (rollout)", "bc_attn": "BC", "dagger_mlp": "DAgger MLP", "dagger_attn": "DAgger atención",
         "ppo_attn": "MAPPO", "dagger_ppo": "DAgger + MAPPO"}
FAM = {"train_medium": "mediano", "train_tight": "ajustado", "train_clustered": "agrupado", "train_lshape": "en L",
       "holdout_large": "grande*", "holdout_ditch": "zanja*", "holdout_far": "lejano*"}


def tex(s: str) -> str:
    """escape underscores and percent signs outside math that are not already escaped."""
    import re
    parts = s.split("$")
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"(?<!\\)([_%])", r"\\\1", parts[i])
    return "$".join(parts)


def load(name: str) -> pd.DataFrame:
    p = RUNS / f"{name}.jsonl"
    if not p.exists():
        return pd.DataFrame()
    df = pd.DataFrame([json.loads(l) for l in p.read_text().splitlines() if l.strip()])
    # a run recomputed after a code or model change is appended later; keep the latest
    if "case" in df:
        df = df.drop_duplicates(subset=["case", "seed"], keep="last")
    if "case" in df:
        df[["group", "method"]] = df["case"].str.split("|", n=1, expand=True)
    return df


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png", dpi=200)
    plt.close(fig)


def latex_table(df: pd.DataFrame, name: str, caption: str, label: str, colfmt: str | None = None):
    cols = list(df.columns)
    colfmt = colfmt or "l" + "r" * (len(cols) - 1)
    lines = [r"\begin{table}[H]", r"\centering", r"\small", rf"\caption{{{caption}}}", rf"\label{{{label}}}",
             r"\begin{adjustbox}{max width=\textwidth}",
             rf"\begin{{tabular}}{{{colfmt}}}", r"\hline", " & ".join(tex(str(c)) for c in cols) + r" \\", r"\hline"]
    for _, r in df.iterrows():
        lines.append(" & ".join(tex(str(v)) for v in r.values) + r" \\")
    lines += [r"\hline", r"\end{tabular}", r"\end{adjustbox}", r"\end{table}"]
    (TAB / f"{name}.tex").write_text("\n".join(lines) + "\n")


def pair(df, group, a, b, col="J"):
    """values of methods a and b on the seeds they share, aligned."""
    x = df[(df.group == group) & (df.method == a)].set_index("seed")[col]
    y = df[(df.group == group) & (df.method == b)].set_index("seed")[col]
    common = sorted(set(x.index) & set(y.index))
    return x.loc[common].values, y.loc[common].values


def fmt(m, h, d=0):
    return f"{m:,.{d}f} $\\pm$ {h:,.{d}f}"


# e1: week-3 checkpoint table

def table_e1():
    df = load("e1_baseline")
    if df.empty:
        return
    rows = []
    for (g, m), s in df.groupby(["group", "method"], sort=False):
        rows.append({"mapa": {"starter": "inicial 15x15"}.get(g, FAM.get(g, g)), "política": LABEL.get(m, m), "semillas": len(s),
                     "J (MXN)": f"{s.J.mean():,.0f}", "T (h)": f"{s.T_h.mean():.2f}",
                     "W ocio (h)": f"{s.W_idle_h.mean():.2f}", "colisiones": int(s.N_collision.sum())})
    latex_table(pd.DataFrame(rows), "e1_baseline", "Línea base clásica en mapas y semillas fijas (punto de control de la semana 3).", "tab:e1")


# e2: main comparison

def main_frame():
    df = load("e2_main")
    o = load("e2_oracle")
    if not o.empty:
        df = pd.concat([df, o], ignore_index=True)
    return df


def table_main(df):
    fams = [f for f in FAM if f in set(df.group)]
    methods = [m for m in ["random", "nearest", "fullest", "earliest_fill", "auction", "selection_hh", "gphh", "learned", "rollout"]
               if m in set(df.method)]
    rows = []
    for m in methods:
        r = {"método": LABEL.get(m, m)}
        for f in fams:
            s = df[(df.group == f) & (df.method == m)].J
            if len(s) >= 2:
                mu, h = ci95(s / 1000)
                r[FAM[f]] = f"{mu:.1f} $\\pm$ {h:.1f}"
            else:
                r[FAM[f]] = "--"
        rows.append(r)
    latex_table(pd.DataFrame(rows), "e2_main",
                "Costo total $J$ (miles de MXN), media $\\pm$ IC 95\\% sobre 20 semillas de prueba (10 para el oráculo). "
                "* = familia nunca vista en entrenamiento.", "tab:main", "l" + "c" * len(fams))


def table_tests(df):
    """paired tests of every method against the proposal baseline (nearest), holm-corrected."""
    rows, ps = [], []
    for f in [f for f in FAM if f in set(df.group)]:
        for m in ["fullest", "earliest_fill", "auction", "selection_hh", "gphh", "learned", "rollout"]:
            a, b = pair(df, f, m, "nearest")
            if len(a) < 3:
                continue
            pj = paired(a, b)
            pw = paired(*pair(df, f, m, "nearest", "W_idle_h"))
            rows.append({"familia": FAM[f], "método": LABEL[m], "n": len(a), "dJ": pj["rel"], "dW": pw["rel"],
                         "p": pj["p_wilcoxon"], "dz": pj["cohen_dz"]})
            ps.append(pj["p_wilcoxon"])
    if not rows:
        return
    adj = holm(ps)
    out = [{"familia": r["familia"], "método": r["método"], "n": r["n"], "$\\Delta J$": f"{100 * r['dJ']:+.1f}\\%",
            "$\\Delta W_{ocio}$": f"{100 * r['dW']:+.1f}\\%", "$p$ (Holm)": f"{a:.3g}", "$d_z$": f"{r['dz']:.2f}",
            "": "*" if a < 0.05 else ""} for r, a in zip(rows, adj)]
    latex_table(pd.DataFrame(out), "e2_tests",
                "Comparación pareada contra la línea base de la propuesta (más cercana): cambio relativo en $J$ y en "
                "ocio de cosechadoras, prueba de rangos con signo de Wilcoxon con corrección de Holm, tamaño de efecto $d_z$.",
                "tab:tests", "llrrrrrc")
    pd.DataFrame(out).to_csv(TAB / "e2_tests.csv", index=False)


def fig_ci(df):
    fams = [f for f in FAM if f in set(df.group)]
    methods = [m for m in ["nearest", "fullest", "earliest_fill", "auction", "selection_hh", "gphh", "learned", "rollout"] if m in set(df.method)]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.6), sharey=True)
    for ax, metric, xl in ((axes[0], "J", r"$J$ relativo a más cercana"), (axes[1], "W_idle_h", r"$W_{ocio}$ relativo a más cercana")):
        for i, f in enumerate(fams):
            base = df[(df.group == f) & (df.method == "nearest")][metric].mean()
            for k, m in enumerate(methods):
                s = df[(df.group == f) & (df.method == m)][metric] / base
                if not len(s):
                    continue
                mu, h = ci95(s)
                y = i + (k - len(methods) / 2) * 0.09
                ax.errorbar(mu, y, xerr=h, fmt="o", ms=3.5, color=COL[m], ecolor=COL[m], elinewidth=1,
                            mec="black", mew=0.4, label=LABEL[m] if i == 0 else None)
        ax.axvline(1.0, color="#323034", lw=0.6, ls="--")
        ax.set_xlabel(xl)
        ax.set_yticks(range(len(fams)))
        ax.set_yticklabels([FAM[f] for f in fams])
    axes[0].invert_yaxis()
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=4, frameon=False)
    fig.tight_layout()
    save(fig, "ci_main")


def fig_jdecomp(df):
    fams = [f for f in ["train_tight", "holdout_large"] if f in set(df.group)]
    methods = [m for m in ["nearest", "auction", "gphh", "learned", "rollout"] if m in set(df.method)]
    if not fams:
        return
    fig, axes = plt.subplots(1, len(fams), figsize=(3.6 * len(fams), 3.2), squeeze=False)
    for ax, f in zip(axes[0], fams):
        bottom = np.zeros(len(methods))
        for t in TERMS:
            if t == "collision":
                continue
            vals = np.array([df[(df.group == f) & (df.method == m)][f"J_{t}"].mean() / 1000 for m in methods])
            ax.bar(range(len(methods)), vals, bottom=bottom, color=TERM_COL[t], label=t, width=0.7)
            bottom += vals
        ax.set_xticks(range(len(methods)))
        ax.set_xticklabels([LABEL[m] for m in methods], rotation=25, ha="right", fontsize=7)
        ax.set_title(f"familia {FAM[f]}")
        ax.set_ylabel(r"$J$ (miles de MXN)")
    h, l = axes[0][0].get_legend_handles_labels()
    names = {"time": "tiempo", "distance": "distancia", "idle": "ocio", "fuel": "combustible", "soil": "suelo",
             "labour": "operadores", "crop": "cultivo"}
    fig.legend(h, [names[x] for x in l], loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=7, frameon=False)
    fig.tight_layout()
    save(fig, "j_decomposition")


def fig_generalisation(df):
    methods = [m for m in ["auction", "gphh", "selection_hh", "learned", "rollout"] if m in set(df.method)]
    fams = [f for f in FAM if f in set(df.group)]
    fig, ax = plt.subplots(figsize=(6.6, 3.0))
    w = 0.8 / max(1, len(methods))
    for k, m in enumerate(methods):
        vals, errs = [], []
        for f in fams:
            s, b = pair(df, f, m, "nearest")
            if len(s):
                mu, h = ci95(100 * (s - b) / b)
            else:
                mu, h = np.nan, 0
            vals.append(mu)
            errs.append(h)
        ax.bar(np.arange(len(fams)) + (k - (len(methods) - 1) / 2) * w, vals, w, yerr=errs, color=COL[m],
               label=LABEL[m], error_kw={"elinewidth": 0.7, "capsize": 1.5})
    ax.axhline(0, color="#323034", lw=0.6)
    split = sum(1 for f in fams if f.startswith("train")) - 0.5
    ax.axvline(split, color="#323034", lw=0.6, ls=":")
    ax.text(split + 0.1, ax.get_ylim()[1] * 0.9, "no vistas en entrenamiento", fontsize=7)
    ax.set_xticks(range(len(fams)))
    ax.set_xticklabels([FAM[f] for f in fams])
    ax.set_ylabel(r"$\Delta J$ vs. más cercana (\%)" if plt.rcParams["text.usetex"] else "ΔJ vs nearest (%)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=5, frameon=False)
    fig.tight_layout()
    save(fig, "generalisation")


def table_cost(df):
    methods = [m for m in ["nearest", "auction", "selection_hh", "gphh", "learned", "rollout"] if m in set(df.method)]
    train = {}
    for name, key in (("learned", "dagger_attn"), ("gphh", "gphh"), ("selection_hh", "selection_hh")):
        p = TRAINING / f"{key}.json"
        if p.exists():
            train[name] = json.loads(p.read_text()).get("train_seconds", 0) / 60
    rows = []
    for m in methods:
        s = df[df.method == m]
        rows.append({"método": LABEL[m], "ms por decisión": f"{s.ms_per_decision.median():.2f}",
                     "s por corrida": f"{s.wall_s.median():.2f}", "entrenamiento (min)": f"{train.get(m, 0):.0f}" if m in train else "--",
                     "interpretable": "sí" if m in ("nearest", "auction", "selection_hh", "gphh") else "no"})
    latex_table(pd.DataFrame(rows), "cost", "Costo computacional e interpretabilidad de cada método (mediana sobre todas las corridas de prueba).", "tab:cost")


# e2b, e3: learning

def fig_bakeoff():
    df = load("e2b_bakeoff")
    main = main_frame()
    if df.empty or main.empty:
        return
    fams = [f for f in FAM if f in set(df.group)]
    models = [m for m in ["bc_attn", "dagger_mlp", "dagger_attn", "ppo_attn", "dagger_ppo"] if m in set(df.method)]
    rows = []
    for m in models:
        r = {"modelo": LABEL[m]}
        for split, fs in (("entrenamiento", [f for f in fams if f.startswith("train")]), ("no vistas", [f for f in fams if f.startswith("holdout")])):
            rel = []
            for f in fs:
                b = main[(main.group == f) & (main.method == "nearest")].set_index("seed").J
                s = df[(df.group == f) & (df.method == m)].set_index("seed").J
                common = sorted(set(b.index) & set(s.index))
                if common:
                    rel.extend(100 * (s.loc[common].values - b.loc[common].values) / b.loc[common].values)
            if rel:
                mu, h = ci95(rel)
                r[f"$\\Delta J$ {split}"] = f"{mu:+.1f} $\\pm$ {h:.1f}\\%"
        meta = TRAINING / f"{m}.json"
        if meta.exists():
            r["min"] = f"{json.loads(meta.read_text()).get('train_seconds', 0) / 60:.0f}"
        rows.append(r)
    latex_table(pd.DataFrame(rows), "bakeoff", "Comparación de modelos de aprendizaje: cambio de $J$ contra la línea base (más cercana) en familias de entrenamiento y no vistas, y tiempo de entrenamiento.", "tab:bakeoff")


def fig_convergence():
    panels = []
    for name, key, ylab in (("dagger_attn", "val_J", "J validación"), ("ppo_attn", "val_J", "J validación"),
                            ("dagger_ppo", "val_J", "J validación"), ("gphh", "best", "mejor J (gen.)")):
        p = TRAINING / f"{name}.json"
        if p.exists():
            panels.append((name, json.loads(p.read_text()), key, ylab))
    if not panels:
        return
    fig, axes = plt.subplots(1, len(panels), figsize=(2.6 * len(panels), 2.6), squeeze=False)
    for ax, (name, meta, key, ylab) in zip(axes[0], panels):
        curve = meta["curve"]
        xs = [c.get("iter", c.get("gen")) for c in curve if key in c]
        ys = [c[key] / 1000 for c in curve if key in c]
        ax.plot(xs, ys, "o-", color=COL.get(name, "#bc80bd"), ms=3)
        if name == "gphh":
            ax.plot([c["gen"] for c in curve], [c["mean"] / 1000 for c in curve], "-", color="#d9d9d9", label="media")
        if name.startswith("ppo"):
            ax.plot([c["iter"] for c in curve], [c["train_J"] / 1000 for c in curve], "-", color="#d9d9d9", lw=0.8, label="entrenamiento")
        ax.set_title(LABEL.get(name, name))
        ax.set_xlim(left=-0.5)
        ax.set_xlabel("iteración" if name != "gphh" else "generación")
        ax.set_ylabel(ylab + " (miles MXN)")
    fig.tight_layout()
    save(fig, "convergence")


def fig_ablation():
    df = load("e3_ablation")
    if df.empty:
        return
    # reference: the same mappo with the full reward and the same 25 iterations
    full = df[df.method == "ablate_none"]
    rows, terms = [], []
    for t in TERMS:
        s = df[df.method == f"ablate_{t}"]
        if s.empty or full.empty:
            continue
        m = s.merge(full, on=["group", "seed"], suffixes=("", "_ref"))
        if m.empty:
            continue
        a = m[["J", "W_idle_h", "N_double", "E_fuel_l"]]
        b = m[["J_ref", "W_idle_h_ref", "N_double_ref", "E_fuel_l_ref"]].set_axis(["J", "W_idle_h", "N_double", "E_fuel_l"], axis=1)
        res = paired(a.J.values, b.J.values)
        rows.append({"término retirado": t, "$\\Delta J$": f"{100 * res['rel']:+.1f}\\%",
                     "$\\Delta W_{ocio}$": f"{100 * paired(a.W_idle_h.values, b.W_idle_h.values)['rel']:+.1f}\\%",
                     "$\\Delta$ suelo": f"{100 * paired(a.N_double.values, b.N_double.values)['rel']:+.1f}\\%",
                     "$\\Delta$ combustible": f"{100 * paired(a.E_fuel_l.values, b.E_fuel_l.values)['rel']:+.1f}\\%",
                     "$p$": f"{res['p_wilcoxon']:.3g}"})
        terms.append((t, res["rel"], res["ci"] / b.J.mean()))
    if not rows:
        return
    latex_table(pd.DataFrame(rows), "ablation", "Ablación de la recompensa: cambio respecto a MAPPO con la recompensa completa y el mismo presupuesto de 25 iteraciones, al retirar un término (familias de entrenamiento, 20 semillas). El término de colisión vale cero en todas las corridas, así que su fila es un control placebo que mide el ruido del entrenamiento.", "tab:ablation")
    fig, ax = plt.subplots(figsize=(4.8, 2.6))
    ax.barh([t for t, _, _ in terms], [100 * r for _, r, _ in terms], xerr=[100 * c for _, _, c in terms],
            color=[TERM_COL[t] for t, _, _ in terms], error_kw={"elinewidth": 0.7})
    ax.axvline(0, color="#323034", lw=0.6)
    ax.set_xlabel(r"$\Delta J$ al retirar el término (\%)" if plt.rcParams["text.usetex"] else "ΔJ (%)")
    ax.invert_yaxis()
    fig.tight_layout()
    save(fig, "ablation")


# e4: fleet

def fig_fleet():
    df = load("e4_fleet")
    if df.empty:
        return
    df["carts"] = df.group.str.replace("carts=", "").astype(int)
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.8))
    for m in [m for m in ["nearest", "auction", "gphh", "learned"] if m in set(df.method)]:
        g = df[df.method == m].groupby("carts")
        mu = g.J.mean() / 1000
        h = g.J.apply(lambda s: ci95(s / 1000)[1])
        axes[0].errorbar(mu.index, mu.values, yerr=h.values, fmt="o-", ms=3, color=COL[m], label=LABEL[m])
        w = g.W_idle_h.mean()
        axes[1].plot(w.index, w.values, "o-", ms=3, color=COL[m])
    axes[0].set_xlabel("carros de grano")
    axes[0].set_ylabel(r"$J$ (miles MXN)")
    axes[1].set_xlabel("carros de grano")
    axes[1].set_ylabel("ocio de cosechadoras (h)")
    for ax in axes:
        ax.set_xticks([1, 2, 3, 4, 5])
        ax.axvspan(4.5, 5.5, color="#d9d9d9", alpha=0.5, lw=0)
    axes[0].text(4.55, axes[0].get_ylim()[1] * 0.97, "fuera de\npresupuesto", fontsize=7, va="top")
    h, l = axes[0].get_legend_handles_labels()
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False)
    save(fig, "fleet")
    from harvest_swarm.experiments import family
    c = family("train_tight")
    m_ = c["machines"]
    budget = float(c["fleet"]["budget_usd"])
    feasible = [n for n in sorted(set(df.carts))
                if c["fleet"]["harvesters"] * m_["harvester"]["price_usd"] + n * m_["cart"]["price_usd"] <= budget]
    rows = []
    for m in [m for m in ["nearest", "auction", "gphh", "learned"] if m in set(df.method)]:
        g = df[df.method == m].groupby("carts").J.mean()
        gf = g[g.index.isin(feasible)]
        best = int(gf.idxmin())
        rows.append({"política": LABEL[m], "carros óptimos (en presupuesto)": best,
                     "J mínimo (miles MXN)": f"{gf.min() / 1000:.1f}", "J con 2 carros": f"{g.get(2, np.nan) / 1000:.1f}",
                     "ocio con 2 carros (h)": f"{df[(df.method == m) & (df.carts == 2)].W_idle_h.mean():.2f}"})
    latex_table(pd.DataFrame(rows), "fleet", f"Dimensionamiento de flota en la familia ajustada (3 cosechadoras, silo a 3 km), con presupuesto de maquinaria de {budget / 1e6:.1f} millones de dólares (hasta {max(feasible)} carros): número de carros que minimiza $J$ para cada política.", "tab:fleet")
    road = load("e4_road")
    if not road.empty:
        road["d"] = road.group.str.replace("road=", "").astype(int)
        fig, ax = plt.subplots(figsize=(3.6, 2.6))
        for m in [m for m in ["nearest", "auction", "learned"] if m in set(road.method)]:
            g = road[road.method == m].groupby("d").W_idle_h.mean()
            ax.plot(g.index / 1000, g.values, "o-", ms=3, color=COL[m], label=LABEL[m])
        ax.set_xlabel("distancia al silo (km)")
        ax.set_ylabel("ocio de cosechadoras (h)")
        ax.legend(loc="upper left", fontsize=7)
        fig.tight_layout()
        save(fig, "silo_distance")


def surrogate_fleet():
    """amortised fleet sizing: predict J from scenario features and cart count,
    leave one family out, and measure the regret of the recommended fleet."""
    df = load("e4_grid")
    if df.empty:
        return
    from sklearn.ensemble import GradientBoostingRegressor
    from harvest_swarm.experiments import family
    df["fam"] = df.group
    df["carts_n"] = df.method.str.replace("carts=", "").astype(int)
    feats = {}
    for f in set(df.fam):
        c = family(f)
        feats[f] = [c["field"]["rows"] * c["field"]["cols"] * c["field"]["cell_size_m"] ** 2 / 1e4, c["field"]["obstacle_frac"],
                    c["field"]["silo_road_m"] / 1000, c["field"]["yield_t_ha"], c["fleet"]["harvesters"]]
    X = np.array([feats[f] + [n] for f, n in zip(df.fam, df.carts_n)])
    y = df.J.values / 1000
    rows = []
    for f in sorted(set(df.fam)):
        tr = df.fam != f
        model = GradientBoostingRegressor(random_state=0).fit(X[tr.values], y[tr.values])
        cand = np.array([feats[f] + [n] for n in range(1, 6)])
        pred = model.predict(cand)
        rec = int(np.argmin(pred)) + 1
        true = df[df.fam == f].groupby("carts_n").J.mean() / 1000
        rows.append({"familia": FAM.get(f, f), "recomendado": rec, "óptimo real": int(true.idxmin()),
                     "regret (\\%)": f"{100 * (true[rec] - true.min()) / true.min():.1f}"})
    latex_table(pd.DataFrame(rows), "surrogate", "Dimensionamiento amortizado: un modelo sustituto (gradient boosting) entrenado sin la familia evaluada recomienda el número de carros; regret = sobrecosto frente al óptimo por búsqueda exhaustiva.", "tab:surrogate")


# e5, e6

def table_supervisor():
    df = load("e5_supervisor")
    if df.empty:
        return
    names = {"none": "ninguno", "rule": "reglas (línea base)", "llm": "NemoClaw (sin sandbox: respaldo)",
             "llm_local": "LLM local 7B (arnés)"}
    by = {m.split("+")[-1]: g.sort_values("seed") for m, g in df.groupby("method")}
    rows = []
    for key in ("none", "rule", "llm", "llm_local"):
        if key not in by:
            continue
        s = by[key]
        r = {"supervisor": names[key], "J (miles MXN)": fmt(*ci95(s.J / 1000), 1), "T (h)": f"{s.T_h.mean():.2f}",
             "cultivo perdido (t)": f"{s.unharvested_kg.mean() / 1000:.1f}",
             "directivas": f"{s['directives'].mean():.1f}" if "directives" in s else "0",
             "inválidas": f"{s['invalid_directives'].mean():.1f}" if "invalid_directives" in s else "0",
             "latencia (s)": f"{s['mean_latency_s'].mean():.1f}" if "mean_latency_s" in s else "0"}
        r["$p$ vs ninguno"] = "--" if key == "none" else f"{paired(s.J.values, by['none'].J.values)['p_wilcoxon']:.2g}"
        r["$p$ vs reglas"] = "--" if key in ("none", "rule") else f"{paired(s.J.values, by['rule'].J.values)['p_wilcoxon']:.2g}"
        rows.append(r)
    latex_table(pd.DataFrame(rows), "supervisor",
                "Capa estratégica en la familia con descomposturas y ventana climática de 2.4~h (20 semillas, despacho por subasta). "
                "Sin el sandbox instalado, el modo NemoClaw recurre al supervisor de reglas en cada llamada. Prueba de Wilcoxon pareada.",
                "tab:supervisor", "lcccccccc")


def table_robustness():
    df = load("e6_robustness")
    if df.empty:
        return
    rows = []
    for (g, m), s in df.groupby(["group", "method"], sort=False):
        rows.append({"pérdida de comandos": g.replace("drop=", ""), "política": LABEL.get(m, m), "J (miles MXN)": fmt(*ci95(s.J / 1000), 1),
                     "comandos perdidos": f"{s.lost_commands.mean():.1f}", "colisiones": int(s.N_collision.sum())})
    latex_table(pd.DataFrame(rows), "robustness", "Robustez ante pérdida de mensajes: los comandos corruptos llevan al agente al estado SAFE\\_HOLD y nunca a una violación.", "tab:robustness")


# conflicts and maps

def fig_conflicts():
    p = ROOT / "results" / "conflicts" / "A_narrow_crossing" / "positions.json"
    if not p.exists():
        return
    pos = json.loads(p.read_text())
    rep = json.loads((ROOT / "results" / "conflicts" / "A_narrow_crossing" / "replay.json").read_text())
    cols = rep["field"]["cols"]
    fig, ax = plt.subplots(figsize=(3.6, 2.8))
    colours = {"C0": "#bc80bd", "C1": "#fdb462", "C2": "#80b1d3", "H0": "#b3de69"}
    for a in ("C0", "C1", "H0"):
        pts = [(r["tick"], r["cell"] // cols) for r in pos if r["agent"] == a and r["cell"] >= 0]
        if pts:
            t, row = zip(*pts)
            ax.plot(t, row, "-", color=colours[a], lw=1.5, label=a)
    ax.axhline(3, color="#323034", lw=0.6, ls="--")
    ax.text(20, 2.85, "zanja (un solo paso)", fontsize=7)
    ax.set_xlim(left=0)
    ax.set_xlabel("tick")
    ax.set_ylabel("fila")
    ax.invert_yaxis()
    ax.legend(loc="lower right", fontsize=7)
    fig.tight_layout()
    save(fig, "conflict_spacetime")
    rep = json.loads((ROOT / "results" / "conflicts" / "report.json").read_text())
    rows = [{"escenario": k.split("/")[0].replace("_", " "), "modo": "reservas" if k.endswith("reserved") else "solo escudo",
             "colisiones": v["collisions"], "bloqueos del escudo": v["shield_blocks"], "ticks": v["ticks"]} for k, v in rep.items()]
    latex_table(pd.DataFrame(rows), "conflicts", "Escenarios de conflicto: con reservas espacio-temporales y solo con el escudo de reglas. Cero colisiones en todos los casos; sin reservas el cruce estrecho entra en livelock.", "tab:conflicts")


def fig_heatmaps():
    from harvest_swarm.config import load_config
    from harvest_swarm.decision.dispatch import make_policy
    from harvest_swarm.sim.engine import Simulation
    cfg = load_config("scenarios/train_tight.yaml")
    pols = ["nearest", "learned"] if (ROOT / "models" / "dagger_attn.pt").exists() else ["nearest", "auction"]
    fig, axes = plt.subplots(1, len(pols), figsize=(7.0, 2.6))
    from matplotlib.colors import ListedColormap
    cmap = ListedColormap(["#f5ecd2", "#fdb462", "#fb8072", "#bc80bd", "#7a4e7b"])
    for ax, pol in zip(axes, pols):
        sim = Simulation(cfg, seed=10000)
        res = sim.run(make_policy(pol, cfg))
        g = np.minimum(sim.field.passes.reshape(sim.field.rows, sim.field.cols), 5).astype(float)
        g[sim.field.kind.reshape(g.shape) == 2] = np.nan
        im = ax.imshow(g, cmap=cmap, vmin=0.5, vmax=5.5, interpolation="nearest")
        ax.set_title(f"{LABEL[pol]}: {res['N_double']} pasadas dobles", fontsize=8)
        ax.set_xticks([])
        ax.set_yticks([])
    cb = fig.colorbar(im, ax=axes, ticks=[1, 2, 3, 4, 5], fraction=0.025)
    cb.ax.set_yticklabels(["1", "2", "3", "4", "5+"])
    cb.set_label("pasadas por celda")
    save(fig, "compaction_heatmaps")


def headline_numbers(df):
    """pooled paired change of the rollout planner vs nearest, written for the slides."""
    out = ROOT / "slides" / "sections"
    rel_j, rel_w = [], []
    for f in FAM:
        a, b = pair(df, f, "rollout", "nearest")
        aw, bw = pair(df, f, "rollout", "nearest", "W_idle_h")
        rel_j.extend((a - b) / b)
        rel_w.extend((aw - bw) / np.maximum(bw, 1e-9))
    if rel_j:
        (out / "num_rollout_j.tex").write_text(f"{100 * np.mean(rel_j):+.1f}\\,\\%")
        (out / "num_rollout_w.tex").write_text(f"{100 * np.mean(rel_w):+.1f}\\,\\%")
        print("rollout vs nearest pooled:", round(100 * np.mean(rel_j), 1), round(100 * np.mean(rel_w), 1), "n", len(rel_j))


def main():
    table_e1()
    df = main_frame()
    if not df.empty:
        table_main(df)
        table_tests(df)
        fig_ci(df)
        fig_jdecomp(df)
        fig_generalisation(df)
        table_cost(df)
        headline_numbers(df)
    fig_bakeoff()
    fig_convergence()
    fig_ablation()
    fig_fleet()
    surrogate_fleet()
    table_supervisor()
    table_robustness()
    fig_conflicts()
    fig_heatmaps()
    print("figures:", sorted(p.name for p in FIG.glob("*.pdf")))
    print("tables:", sorted(p.name for p in TAB.glob("*.tex")))


if __name__ == "__main__":
    main()
